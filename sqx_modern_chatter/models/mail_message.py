import csv
import io
from textwrap import shorten

from markupsafe import Markup, escape

from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.osv import expression
from odoo.tools import SQL, html2plaintext
from odoo.tools.sql import escape_psql

from odoo.addons.mail.tools.discuss import Store

DEFAULT_PIN_LIMIT = 5
REMINDER_PREVIEW_LENGTH = 300
EXPORT_LIMIT = 10000
# Words of a search term beyond this one are ignored.
MAX_SEARCH_WORDS = 10
# Spreadsheet apps run a cell starting with one of these as a formula.
CSV_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


class MailMessage(models.Model):
    _inherit = "mail.message"

    # Odoo rewrites parent_id to thread its own way (the latest message in
    # Odoo 19, the first one in Odoo 18): the message a reply answers is kept
    # here, and only these replies are shown as threads.
    sqx_reply_to_id = fields.Many2one(
        "mail.message", "Reply To", readonly=True, index="btree_not_null", ondelete="set null",
    )

    def _extras_to_store(self, store, format_reply):
        super()._extras_to_store(store, format_reply=format_reply)
        if not format_reply:
            return
        for message in self.filtered(lambda message: message.sqx_reply_to_id._filtered_access("read")):
            store.add(message, {"sqx_reply_to_id": Store.one(message.sqx_reply_to_id, format_reply=False)})

    @api.model
    def _sqx_note_domain(self):
        return [
            ("message_type", "=", "comment"),
            "|", ("is_internal", "=", True), ("subtype_id.internal", "=", True),
        ]

    @api.model
    def _sqx_type_domain(self, kind):
        """Splits the chatter in three: messages, internal notes and system logs."""
        if kind == "note":
            return self._sqx_note_domain()
        if kind == "log":
            return [("message_type", "=", "notification")]
        if kind == "message":
            # Everything that is neither a log nor an internal note.
            return [
                ("message_type", "!=", "notification"),
                "|", ("message_type", "!=", "comment"),
                "&", ("is_internal", "=", False),
                "|", ("subtype_id", "=", False), ("subtype_id.internal", "=", False),
            ]
        return []

    @api.model
    def _sqx_chatter_filter_domain(self, filters, thread=None):
        """Domain of the chatter filters sent by the web client.

        Unknown keys and malformed values are ignored: a filter never widens
        the result, it can only narrow what the standard access rules return.
        """
        if not isinstance(filters, dict):
            return []
        partner = self.env.user.partner_id
        domain = self._sqx_type_domain(filters.get("type"))
        author_ids = [int(author_id) for author_id in filters.get("author_ids") or [] if str(author_id).isdigit()]
        if author_ids:
            domain = expression.AND([domain, [("author_id", "in", author_ids)]])
        for key, operator in (("date_from", ">="), ("date_to", "<=")):
            value = filters.get(key)
            if not value:
                continue
            try:
                date = fields.Datetime.to_datetime(value)
            except ValueError:
                continue
            domain = expression.AND([domain, [("date", operator, date)]])
        if filters.get("mentions_me"):
            domain = expression.AND([domain, [("partner_ids", "in", partner.ids)]])
        if filters.get("starred"):
            domain = expression.AND([domain, [("starred_partner_ids", "in", partner.ids)]])
        if filters.get("pinned"):
            domain = expression.AND([domain, [("pinned_at", "!=", False)]])
        if filters.get("attachments"):
            domain = expression.AND([domain, [("attachment_ids", "!=", False)]])
        if filters.get("exclude_logs"):
            domain = expression.AND([domain, [("message_type", "!=", "notification")]])
        field_ids = [int(field_id) for field_id in filters.get("tracked_field_ids") or [] if str(field_id).isdigit()]
        if field_ids and thread:
            domain = expression.AND([domain, [("id", "in", self._sqx_tracked_message_ids(thread, field_ids))]])
        new_after_id = filters.get("new_after_id")
        if str(new_after_id or "").isdigit() and int(new_after_id):
            domain = expression.AND([domain, [
                ("id", ">", int(new_after_id)),
                "|", ("author_id", "=", False), ("author_id", "!=", partner.id),
            ]])
        return domain

    @api.model
    def _message_fetch(self, domain, search_term=None, before=None, after=None, around=None, limit=30):
        thread = self._sqx_context_thread()
        filter_domain = self._sqx_chatter_filter_domain(self.env.context.get("sqx_chatter_filters"), thread=thread)
        if search_term and search_term.strip() and thread is not None:
            # The chatter of a record replaces the standard search by its own.
            filter_domain = expression.AND([filter_domain, self._sqx_full_text_domain(thread, search_term)])
            search_term = None
        if not filter_domain:
            return super()._message_fetch(
                domain, search_term=search_term, before=before, after=after, around=around, limit=limit,
            )
        domain = expression.AND([domain, filter_domain])
        res = super()._message_fetch(
            domain, search_term=search_term, before=before, after=after, around=around, limit=limit,
        )
        if "count" not in res:
            res["count"] = self.search_count(domain)
        return res

    @api.model
    def _sqx_context_thread(self):
        """The record whose chatter is fetched, as given by the web client."""
        model, res_id = self.env.context.get("sqx_chatter_thread") or (None, None)
        if model not in self.env or not str(res_id).isdigit():
            return None
        return self.env[model].browse(int(res_id))

    @api.model
    def _sqx_full_text_domain(self, thread, search_term):
        """Messages of the thread that contain every word of the search term.

        A word is found in the text of the message without its markup, the
        subject, the author name or email, the file names, the subtype and the
        values and labels of the changed fields.
        """
        words = list(dict.fromkeys(search_term.lower().split()))[:MAX_SEARCH_WORDS]
        message_ids = None
        for word in words:
            found = self._sqx_full_text_word_ids(thread, word)
            message_ids = found if message_ids is None else message_ids & found
            if not message_ids:
                break
        return [("id", "in", sorted(message_ids or []))]

    @api.model
    def _sqx_full_text_word_ids(self, thread, word):
        """Ids of the messages of the thread where the word is found."""
        pattern = f"%{escape_psql(word)}%"
        # The body is HTML: a text typed in the editor keeps its quotes, a
        # text posted as plain text is escaped ("'" saved as "&#39;").
        html_pattern = f"%{escape_psql(str(escape(word)))}%"
        unaccent = self.env.registry.unaccent

        def ilike(column, value):
            # Same comparison as the ilike operator of the ORM.
            return SQL("%s ILIKE %s", unaccent(column), unaccent(SQL("%s", value)))

        text = SQL("regexp_replace(COALESCE(message.body, ''), '<[^>]*>', ' ', 'g')")
        conditions = [
            ilike(text, pattern),
            ilike(SQL("message.subject"), pattern),
            ilike(SQL("message.email_from"), pattern),
            ilike(SQL("author.name"), pattern),
        ]
        if html_pattern != pattern:
            conditions.append(ilike(text, html_pattern))
        self.env["res.partner"].flush_model(["name"])
        self.flush_model(["model", "res_id", "body", "subject", "email_from", "author_id"])
        self.env.cr.execute(SQL(
            """
            SELECT message.id
              FROM mail_message message
         LEFT JOIN res_partner author ON author.id = message.author_id
             WHERE message.model = %s AND message.res_id = %s AND (%s)
            """,
            thread._name,
            thread.id,
            SQL(" OR ").join(conditions),
        ))
        found = {row[0] for row in self.env.cr.fetchall()}
        thread_domain = [("model", "=", thread._name), ("res_id", "=", thread.id)]
        # sudo: attachments and subtypes are shown with the message, which
        # the final search still checks.
        found.update(self.sudo().search(expression.AND([thread_domain, [
            "|", ("attachment_ids.name", "=ilike", pattern), ("subtype_id.description", "=ilike", pattern),
        ]])).ids)
        # sudo: tracking values are admin-only, access is checked per field.
        trackings = self.env["mail.tracking.value"].sudo().search(expression.AND([
            [("mail_message_id.model", "=", thread._name), ("mail_message_id.res_id", "=", thread.id)],
            self._sqx_tracking_values_domain(word),
        ]))
        found.update(trackings._filter_has_field_access(self.env).mail_message_id.ids)
        return found

    @api.model
    def _sqx_tracking_values_domain(self, word):
        """Changed values and field labels matching the word, as the search of Odoo 19 does."""
        pattern = f"%{escape_psql(word)}%"
        domain = expression.OR([[(field_name, "=ilike", pattern)] for field_name in (
            "old_value_char", "new_value_char", "old_value_text", "new_value_text",
            "field_id.name", "field_id.field_description",
        )])
        try:
            number = float(word)
        except ValueError:
            return domain
        epsilon = 1e-9  # the float values are stored rounded
        domain = expression.OR([domain] + [
            [(field_name, ">=", number - epsilon), (field_name, "<=", number + epsilon)]
            for field_name in ("old_value_float", "new_value_float")
        ])
        if number.is_integer() and abs(number) < 2 ** 31:
            domain = expression.OR([domain] + [
                [(field_name, "=", int(number))] for field_name in ("old_value_integer", "new_value_integer")
            ])
        return domain

    @api.model
    def _sqx_tracked_message_ids(self, thread, field_ids):
        """Messages of the thread that changed one of the fields, among the fields the user may read."""
        # sudo: tracking values are admin-only, access is checked per field below.
        trackings = self.env["mail.tracking.value"].sudo().search([
            ("field_id", "in", field_ids),
            ("mail_message_id.model", "=", thread._name),
            ("mail_message_id.res_id", "=", thread.id),
        ])
        return trackings._filter_has_field_access(self.env).mail_message_id.ids

    @api.model
    def _sqx_thread_domain(self, thread):
        return [
            ("model", "=", thread._name),
            ("res_id", "=", thread.id),
            ("message_type", "!=", "user_notification"),
        ]

    @api.model
    def _sqx_chatter_filter_data(self, thread):
        """Counts per message type and the authors of a thread, for the filter bar."""
        domain = self._sqx_thread_domain(thread)
        counts = {
            kind: self.search_count(expression.AND([domain, self._sqx_type_domain(kind)]))
            for kind in ("message", "note", "log")
        }
        counts["all"] = sum(counts.values())
        authors = [
            # sudo: an author name is already shown on the message itself.
            {"id": author.id, "name": author.sudo().display_name, "count": count}
            for author, count in self._read_group(domain, ["author_id"], ["__count"])
            if author
        ]
        authors.sort(key=lambda author: (-author["count"], author["name"] or ""))
        return {"counts": counts, "authors": authors, "tracked_fields": self._sqx_tracked_fields(thread)}

    @api.model
    def _sqx_tracked_fields(self, thread):
        """Fields changed at least once on the thread, that the user may read."""
        # sudo: tracking values are admin-only, access is checked per field.
        trackings = self.env["mail.tracking.value"].sudo().search([
            ("mail_message_id.model", "=", thread._name),
            ("mail_message_id.res_id", "=", thread.id),
            ("field_id", "!=", False),
        ])._filter_has_field_access(self.env)
        counts = {}
        for tracking in trackings:
            counts.setdefault(tracking.field_id, set()).add(tracking.mail_message_id.id)
        fields_info = thread.fields_get([field.name for field in counts], attributes=["string"])
        tracked = [
            {
                "id": field.id,
                "name": fields_info.get(field.name, {}).get("string") or field.field_description,
                "count": len(message_ids),
            }
            for field, message_ids in counts.items()
        ]
        return sorted(tracked, key=lambda field: field["name"])

    def _sqx_kind(self):
        self.ensure_one()
        if self.message_type == "notification":
            return "log"
        if self.filtered_domain(self._sqx_note_domain()):
            return "note"
        return "message"

    @api.model
    def _sqx_export_csv(self, thread, filters=None, search_term=None):
        """The chatter of a record as CSV, with the same filters as on screen."""
        messages = self.with_context(
            sqx_chatter_filters=filters, sqx_chatter_thread=(thread._name, thread.id),
        )._message_fetch(
            self._sqx_thread_domain(thread), search_term=search_term or None, limit=EXPORT_LIMIT,
        )["messages"]
        kinds = {"message": self.env._("Message"), "note": self.env._("Note"), "log": self.env._("Log")}
        stream = io.StringIO()
        writer = csv.writer(stream)
        writer.writerow([
            self.env._("Date"), self.env._("Type"), self.env._("Author"), self.env._("Subject"),
            self.env._("Content"), self.env._("Changes"), self.env._("Attachments"),
        ])
        for message in messages.sorted("id"):
            # sudo: tracking values are admin-only, access is checked per field.
            trackings = message.sudo().tracking_value_ids._filter_has_field_access(self.env)
            changes = "; ".join(
                "%s: %s -> %s" % (
                    tracking["changedField"],
                    tracking["oldValue"]["value"] if tracking["oldValue"]["value"] not in (None, False) else "",
                    tracking["newValue"]["value"] if tracking["newValue"]["value"] not in (None, False) else "",
                )
                for tracking in trackings._tracking_value_format()
            )
            row = [
                fields.Datetime.context_timestamp(self, message.date).strftime("%Y-%m-%d %H:%M"),
                kinds[message._sqx_kind()],
                message.author_id.display_name or message.email_from or "",
                message.subject or "",
                html2plaintext(message.body or "").strip(),
                changes,
                ", ".join(message.attachment_ids.mapped("name")),
            ]
            writer.writerow([
                "'" + value if isinstance(value, str) and value.startswith(CSV_FORMULA_PREFIXES) else value
                for value in row
            ])
        return stream.getvalue().encode("utf-8-sig")

    def _sqx_get_thread(self):
        """Returns the record this chatter message belongs to."""
        self.ensure_one()
        if (
            not self.model or not self.res_id or self.model == "discuss.channel"
            or self.model not in self.env
            or not isinstance(self.env[self.model], self.env.registry["mail.thread"])
        ):
            raise UserError(self.env._("This action is only available on messages of a record."))
        if self.message_type == "user_notification":
            raise UserError(self.env._("This action is not available on this message."))
        return self.env[self.model].browse(self.res_id)

    def _sqx_check_post_access(self):
        """Requires the right to post on the record, as for any chatter change."""
        thread = self._sqx_get_thread()
        mode = thread._get_mail_message_access(thread.ids, "create")
        thread.check_access(mode)
        return thread

    @api.model
    def _sqx_pin_limit(self):
        value = self.env["ir.config_parameter"].sudo().get_param("sqx_modern_chatter.pin_limit")
        try:
            return max(int(value), 1)
        except (TypeError, ValueError):
            return DEFAULT_PIN_LIMIT

    def _sqx_set_pinned(self, pinned):
        """Pins or unpins a chatter message for everyone who can read the record."""
        self.ensure_one()
        thread = self._sqx_check_post_access()
        if bool(self.pinned_at) == bool(pinned):
            return {"pinned_at": self.pinned_at}
        if pinned:
            limit = self._sqx_pin_limit()
            pinned_count = self.search_count([
                ("model", "=", thread._name),
                ("res_id", "=", thread.id),
                ("pinned_at", "!=", False),
            ])
            if pinned_count >= limit:
                raise UserError(self.env._(
                    "A record can have up to %(limit)s pinned messages. Unpin one first.",
                    limit=limit,
                ))
        self.flush_recordset(["pinned_at"])
        # Plain SQL like Discuss does: a pin must not mark the message as edited.
        self.env.cr.execute(SQL(
            "UPDATE mail_message SET pinned_at = %s WHERE id = %s",
            fields.Datetime.now() if pinned else None,
            self.id,
        ))
        self.invalidate_recordset(["pinned_at"])
        return {"pinned_at": self.pinned_at}

    def _sqx_create_reminder(self, date_deadline):
        """Creates a to-do activity for the current user that points to this message."""
        self.ensure_one()
        thread = self._sqx_get_thread()
        if not isinstance(thread, self.env.registry["mail.activity.mixin"]):
            raise UserError(self.env._("Activities are not available on this kind of record."))
        date_deadline = fields.Date.to_date(date_deadline)
        if not date_deadline:
            raise UserError(self.env._("Choose a date for the reminder."))
        activity_type = self.env.ref("mail.mail_activity_data_todo", raise_if_not_found=False)
        preview = shorten(html2plaintext(self.body or ""), REMINDER_PREVIEW_LENGTH, placeholder="...")
        note = Markup("<p>%s</p>") % self.env._("Reminder about a message from %(author)s:", author=self.author_id.display_name or self.email_from or "")
        if preview:
            note += Markup("<blockquote>%s</blockquote>") % preview
        note += Markup('<p><a href="/mail/message/%s">%s</a></p>') % (self.id, self.env._("Open the message"))
        return self.env["mail.activity"].create({
            "res_model_id": self.env["ir.model"]._get_id(thread._name),
            "res_id": thread.id,
            "activity_type_id": activity_type.id if activity_type else False,
            "summary": self.env._("Follow up on a message"),
            "note": note,
            "date_deadline": date_deadline,
            "user_id": self.env.uid,
        })
