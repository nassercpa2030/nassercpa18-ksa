import ast
import os
import re
import tempfile
import zipfile

import requests
from cryptography.fernet import Fernet, InvalidToken

from odoo import api, fields, models
from odoo.exceptions import UserError

MAX_FILE = 2 * 1024 * 1024
URL_RE = re.compile(r"^https://github\.com/([\w.-]+)/([\w.-]+?)(?:\.git)?(?:/tree/([^?#]+?))?/?$")


class AiRepo(models.Model):
    _name = "ai.repo"
    _description = "AI Repository"

    name = fields.Char("الاسم", required=True)
    url = fields.Char("لينك المستودع", required=True)
    branch = fields.Char("Branch", default="main")
    token = fields.Char("GitHub Token", compute="_compute_secrets", inverse="_inverse_token")
    token_enc = fields.Char(copy=False)
    provider = fields.Selection(
        [("anthropic", "Claude"), ("openai", "OpenAI")], "المزود", default="anthropic", required=True)
    ai_model = fields.Char("اسم الموديل", default="claude-sonnet-5-6", required=True)
    api_key = fields.Char("API Key", compute="_compute_secrets", inverse="_inverse_api_key")
    api_key_enc = fields.Char(copy=False)
    instructions = fields.Text(
        "تعليمات للـAI", default="رد بالعربي. اعتمد على التقرير فقط ولا تفترض أي شيء غير موجود فيه.")
    order = fields.Text("الأمر")
    answer = fields.Text("رد الـAI", readonly=True)
    report = fields.Text("تقرير المتطلبات", readonly=True)
    last_scan = fields.Datetime("آخر فحص", readonly=True)

    def _fernet(self):
        key = os.environ.get("AI_ERP_KEY")
        if not key:
            raise UserError("اضبط متغير البيئة AI_ERP_KEY على السيرفر الأول (شوف README).")
        return Fernet(key.encode())

    def _decrypt(self, value):
        if not value:
            return False
        try:
            return self._fernet().decrypt(value.encode()).decode()
        except InvalidToken:
            raise UserError("AI_ERP_KEY اتغير. اكتب الـToken والـAPI Key من جديد.")

    @api.depends("token_enc", "api_key_enc")
    def _compute_secrets(self):
        # The stored secret is never sent back to the browser.
        for rec in self:
            rec.token = "********" if rec.token_enc else False
            rec.api_key = "********" if rec.api_key_enc else False

    def _set_secret(self, source, target):
        for rec in self:
            value = rec[source]
            if value != "********":
                rec[target] = value and self._fernet().encrypt(value.strip().encode()).decode()

    def _inverse_token(self):
        self._set_secret("token", "token_enc")

    def _inverse_api_key(self):
        self._set_secret("api_key", "api_key_enc")

    def _download(self):
        match = URL_RE.match((self.url or "").strip())
        if not match:
            raise UserError("اللينك لازم يكون بالشكل https://github.com/owner/repo")
        owner, repo, url_branch = match.groups()
        headers = {"Accept": "application/vnd.github+json"}
        if self.token_enc:
            headers["Authorization"] = "Bearer %s" % self._decrypt(self.token_enc)
        api_url = "https://api.github.com/repos/%s/%s/zipball/%s" % (
            owner, repo, url_branch or self.branch or "main")
        limit_mb = int(self.env["ir.config_parameter"].sudo().get_param(
            "ai_erp_agent.max_zip_mb", 1024))
        data = tempfile.TemporaryFile()  # on disk, deleted when closed
        try:
            with requests.get(api_url, headers=headers, stream=True, timeout=60) as res:
                if res.status_code != 200:
                    raise UserError(
                        "GitHub رجّع %s. راجع اللينك والـbranch وصلاحية الـtoken." % res.status_code)
                for chunk in res.iter_content(1024 * 1024):
                    data.write(chunk)
                    if data.tell() > limit_mb * 1024 * 1024:
                        raise UserError("المستودع أكبر من %sMB." % limit_mb)
        except requests.RequestException:
            raise UserError("تعذر الاتصال بـGitHub.")
        data.seek(0)
        return data

    def action_analyze(self):
        self.ensure_one()
        modules, libs, reqs, found, errors = {}, set(), set(), [], []
        with self._download() as data, zipfile.ZipFile(data) as archive:
            for info in archive.infolist():
                path = info.filename.split("/", 1)[-1]
                base = os.path.basename(path)
                if info.is_dir() or not (base.endswith(".py") or base == "requirements.txt"):
                    continue
                if info.file_size > MAX_FILE:
                    errors.append("%s: ملف كبير، ما اتقراش" % path)
                    continue
                try:
                    text = archive.read(info).decode("utf-8-sig")
                    if base == "requirements.txt":
                        reqs.update(
                            l.strip() for l in text.splitlines()
                            if l.strip() and not l.startswith("#"))
                    elif base == "__manifest__.py":
                        data = ast.literal_eval(text)
                        modules[os.path.basename(os.path.dirname(path))] = data
                        libs.update(data.get("external_dependencies", {}).get("python", []))
                    else:
                        # Parsed only, never executed.
                        for node in ast.walk(ast.parse(text)):
                            if isinstance(node, ast.ClassDef):
                                found += self._class_info(node, path)
                except (SyntaxError, ValueError, UnicodeDecodeError):
                    errors.append("%s: تعذر قراءته" % path)
        depends = {d for m in modules.values() for d in m.get("depends", [])}
        known = set(self.env["ir.module.module"].sudo().search(
            [("name", "in", list(depends))]).mapped("name"))
        missing = sorted(depends - known - set(modules))
        lines = ["عدد الموديولات: %s" % len(modules), "", "== الموديولات =="]
        lines += ["%s | الإصدار: %s | يعتمد على: %s" % (
            n, m.get("version", "غير مكتوب"), ", ".join(m.get("depends", [])))
            for n, m in sorted(modules.items())]
        lines += ["", "== Dependencies مش موجودة في المستودع ولا في هذا السيرفر =="]
        lines += missing or ["لا يوجد"]
        lines += ["", "== مكتبات Python =="] + (sorted(libs | reqs) or ["لا يوجد"])
        lines += ["", "== الموديلات والدوال =="] + found
        lines += ["", "== ملفات فيها مشاكل =="] + (errors or ["لا يوجد"])
        self.write({"report": "\n".join(lines), "last_scan": fields.Datetime.now()})

    def _class_info(self, node, path):
        names = []
        for item in node.body:
            if isinstance(item, ast.Assign) and any(
                    getattr(t, "id", "") in ("_name", "_inherit") for t in item.targets):
                try:
                    value = ast.literal_eval(item.value)
                except ValueError:
                    continue
                names += value if isinstance(value, list) else [value]
        if not names:
            return []
        methods = [i.name for i in node.body if isinstance(i, ast.FunctionDef)]
        return ["%s | %s | %s" % (
            ", ".join(dict.fromkeys(map(str, names))), path, ", ".join(methods))]

    def action_ask(self):
        self.ensure_one()
        if not (self.report and self.order):
            raise UserError("محتاج تقرير (دوس تحليل) وأمر.")
        prompt = "التقرير:\n%s\n\nالأمر:\n%s" % (self.report[:150000], self.order)
        self.answer = self._call_ai(self.instructions or "", [{"role": "user", "content": prompt}])

    def _call_ai(self, system, messages):
        self.ensure_one()
        if not self.api_key_enc:
            raise UserError("اكتب الـAPI Key في شاشة المستودع الأول.")
        key = self._decrypt(self.api_key_enc)
        if self.provider == "anthropic":
            url = "https://api.anthropic.com/v1/messages"
            headers = {"x-api-key": key, "anthropic-version": "2023-06-01"}
            body = {"model": self.ai_model, "max_tokens": 4000, "system": system,
                    "messages": messages}
        else:
            url = "https://api.openai.com/v1/chat/completions"
            headers = {"Authorization": "Bearer %s" % key}
            body = {"model": self.ai_model,
                    "messages": [{"role": "system", "content": system}] + messages}
        try:
            res = requests.post(url, headers=headers, json=body, timeout=100)
            res.raise_for_status()
            data = res.json()
        except (requests.RequestException, ValueError) as err:
            status = getattr(getattr(err, "response", None), "status_code", "")
            raise UserError("فشل الاتصال بمزود الـAI %s. راجع المفتاح واسم الموديل." % status)
        if self.provider == "anthropic":
            return "".join(b.get("text", "") for b in data["content"])
        else:
            return data["choices"][0]["message"]["content"]
