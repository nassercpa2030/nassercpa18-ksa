from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from odoo.addons.mail.tools.discuss import Store

from .common import SqxChatterCase


@tagged("post_install", "-at_install")
class TestChatterPin(SqxChatterCase):

    def test_pin_and_unpin(self):
        write_date = self.msg_comment.write_date
        self.msg_comment.with_user(self.user_b)._sqx_set_pinned(True)
        self.assertTrue(self.msg_comment.pinned_at)
        self.assertEqual(self.msg_comment.write_date, write_date, "A pin is not an edit")
        self.msg_comment.with_user(self.user_b)._sqx_set_pinned(False)
        self.assertFalse(self.msg_comment.pinned_at)

    def test_pin_limit(self):
        self.env["ir.config_parameter"].set_param("sqx_modern_chatter.pin_limit", "2")
        self.msg_comment.with_user(self.user_a)._sqx_set_pinned(True)
        self.msg_note.with_user(self.user_a)._sqx_set_pinned(True)
        with self.assertRaises(UserError):
            self.msg_log.with_user(self.user_a)._sqx_set_pinned(True)
        # Pinning an already pinned message is not a new pin.
        self.msg_note.with_user(self.user_a)._sqx_set_pinned(True)

    def test_pin_requires_post_access(self):
        with self.assertRaises(AccessError):
            self.msg_comment.with_user(self.portal_user)._sqx_set_pinned(True)
        self.assertFalse(self.msg_comment.pinned_at)

    def test_channel_messages_are_left_to_discuss(self):
        channel = self.env["discuss.channel"].create({"name": "General chatter test"})
        message = channel.message_post(body="Channel message", message_type="comment")
        with self.assertRaises(UserError):
            message._sqx_set_pinned(True)

    def test_pinned_messages_in_thread_data(self):
        self.msg_note.with_user(self.user_a)._sqx_set_pinned(True)
        result = Store(
            self.partner.with_user(self.user_a), as_thread=True, request_list=["sqxPinnedMessages"],
        ).get_result()
        thread = next(thread for thread in result["mail.thread"] if thread["id"] == self.partner.id)
        self.assertEqual(thread["sqxPinnedMessages"], [self.msg_note.id])
        self.assertIn(self.msg_note.id, [message["id"] for message in result["mail.message"]])

    def test_uninstall_hook_unpins_chatter_messages(self):
        from odoo.addons.sqx_modern_chatter.hooks import uninstall_hook
        self.msg_note.with_user(self.user_a)._sqx_set_pinned(True)
        uninstall_hook(self.env)
        self.msg_note.invalidate_recordset(["pinned_at"])
        self.assertFalse(self.msg_note.pinned_at)


@tagged("post_install", "-at_install")
class TestChatterReplies(SqxChatterCase):

    def test_only_replies_made_on_purpose_are_flagged(self):
        automatic = self.partner.message_post(body="Posted without the Reply action", parent_id=self.msg_note.id)
        self.assertFalse(automatic.sqx_reply_to_id)
        reply = self.partner.with_user(self.user_b).with_context(sqx_chatter_reply=True).message_post(
            body="Answer", message_type="comment", subtype_xmlid="mail.mt_note", parent_id=self.msg_note.id,
        )
        self.assertEqual(reply.sqx_reply_to_id, self.msg_note)

    def test_parent_of_another_record_is_not_a_reply(self):
        other = self.env["res.partner"].create({"name": "Other"})
        message = other.with_context(sqx_chatter_reply=True).message_post(body="x", parent_id=self.msg_note.id)
        self.assertFalse(message.sqx_reply_to_id)
