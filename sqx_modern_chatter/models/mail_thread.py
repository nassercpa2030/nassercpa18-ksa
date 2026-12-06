from odoo import models

from odoo.addons.mail.tools.discuss import Store


class MailThread(models.AbstractModel):
    _inherit = "mail.thread"

    def message_post(self, *, parent_id=False, **kwargs):
        message = super().message_post(parent_id=parent_id, **kwargs)
        # Set by the Reply action of the chatter, see thread_model_patch.js.
        if parent_id and self.env.context.get("sqx_chatter_reply"):
            replied = self.env["mail.message"].sudo().browse(parent_id).exists()
            if (replied.model, replied.res_id) == (self._name, self.id):
                # sudo: the author of a message cannot write it, the link is display only.
                message.sudo().sqx_reply_to_id = replied
        return message

    def _thread_to_store(self, store: Store, /, *, fields=None, request_list=None):
        super()._thread_to_store(store, fields=fields, request_list=request_list)
        if not request_list or "sqxPinnedMessages" not in request_list:
            return
        for thread in self:
            pinned_messages = self.env["mail.message"].search([
                ("model", "=", thread._name),
                ("res_id", "=", thread.id),
                ("pinned_at", "!=", False),
            ], order="pinned_at desc, id desc")
            store.add(thread, {"sqxPinnedMessages": Store.many(pinned_messages)}, as_thread=True)
