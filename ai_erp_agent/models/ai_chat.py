from odoo import api, fields, models
from odoo.exceptions import UserError

RULES = (
    "أنت المساعد الرئيسي AI ERP Agent. هذه النسخة قراءة فقط: لا تستطيع إنشاء أو تعديل أي سجل "
    "في Odoo، فلا تدّعِ أنك نفذت شيئاً. لا تفترض أسماء موديلات أو دوال غير موجودة في التقرير."
)


class AiChat(models.Model):
    _name = "ai.chat"
    _description = "AI Chat"
    _order = "id desc"

    name = fields.Char(required=True, default="محادثة جديدة")
    repo_id = fields.Many2one("ai.repo", required=True, ondelete="cascade")
    user_id = fields.Many2one("res.users", default=lambda self: self.env.user, required=True)
    message_ids = fields.One2many("ai.chat.message", "chat_id")

    @api.model
    def load_screen(self):
        return {
            "repos": self.env["ai.repo"].search_read([], ["name", "last_scan"]),
            "chats": self.search_read([("user_id", "=", self.env.uid)], ["name", "repo_id"]),
        }

    def get_messages(self):
        self.ensure_one()
        return [{"id": m.id, "role": m.role, "content": m.content, "model": m.model_used}
                for m in self.message_ids]

    def send(self, text):
        self.ensure_one()
        text = (text or "").strip()
        if not text or self.user_id != self.env.user:
            raise UserError("رسالة غير صالحة.")
        repo = self.repo_id
        system = "%s\n%s\n\nتقرير المستودع:\n%s" % (
            RULES, repo.instructions or "", (repo.report or "لم يتم التحليل بعد.")[:150000])
        history = [{"role": m.role, "content": m.content} for m in self.message_ids[-20:]]
        answer = repo._call_ai(system, history + [{"role": "user", "content": text}])
        if not self.message_ids:
            self.name = text[:50]
        self.env["ai.chat.message"].create([
            {"chat_id": self.id, "role": "user", "content": text},
            {"chat_id": self.id, "role": "assistant", "content": answer,
             "model_used": repo.ai_model},
        ])
        return self.get_messages()


class AiChatMessage(models.Model):
    _name = "ai.chat.message"
    _description = "AI Chat Message"
    _order = "id"

    chat_id = fields.Many2one("ai.chat", required=True, ondelete="cascade", index=True)
    role = fields.Selection([("user", "المستخدم"), ("assistant", "AI")], required=True)
    content = fields.Text(required=True)
    model_used = fields.Char()
