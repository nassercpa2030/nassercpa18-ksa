/** @odoo-module **/
import { Component, onWillStart, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";

class AiChat extends Component {
    static template = "ai_erp_agent.Chat";
    static props = ["*"];

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.state = useState({
            repos: [], chats: [], repoId: 0, chatId: 0, messages: [], draft: "", busy: false,
        });
        onWillStart(() => this.load());
    }
    async load() {
        Object.assign(this.state, await this.orm.call("ai.chat", "load_screen", []));
        this.state.repoId ||= this.state.repos[0]?.id || 0;
    }
    newChat() {
        Object.assign(this.state, { chatId: 0, messages: [] });
    }
    async openChat(chat) {
        this.state.messages = await this.orm.call("ai.chat", "get_messages", [[chat.id]]);
        Object.assign(this.state, { chatId: chat.id, repoId: chat.repo_id[0] });
    }
    openRepos() {
        this.action.doAction("ai_erp_agent.ai_repo_action");
    }
    async send() {
        const s = this.state;
        const text = s.draft.trim();
        if (!text || !s.repoId || s.busy) {
            return;
        }
        s.busy = true;
        try {
            if (!s.chatId) {
                [s.chatId] = await this.orm.create("ai.chat", [{ repo_id: Number(s.repoId) }]);
            }
            s.messages = await this.orm.call("ai.chat", "send", [[s.chatId], text]);
            s.draft = "";
            await this.load();
        } finally {
            s.busy = false;
        }
    }
}
registry.category("actions").add("ai_erp_agent.chat", AiChat);
