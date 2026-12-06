from odoo import http
from odoo.http import request

from odoo.addons.mail.controllers.thread import ThreadController


class SqxThreadController(ThreadController):
    @http.route()
    def mail_thread_messages(self, thread_model, thread_id, search_term=None, before=None, after=None, around=None, limit=30, sqx_filters=None):
        # Sent by the chatter of a record, even without filter, for its search.
        if isinstance(sqx_filters, dict):
            request.update_context(
                sqx_chatter_filters=sqx_filters, sqx_chatter_thread=(thread_model, thread_id),
            )
        return super().mail_thread_messages(
            thread_model, thread_id, search_term=search_term, before=before, after=after, around=around, limit=limit,
        )
