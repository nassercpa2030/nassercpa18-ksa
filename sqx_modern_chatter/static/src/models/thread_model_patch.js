import { Record } from "@mail/core/common/record";
import { Thread } from "@mail/core/common/thread_model";
import { compareDatetime } from "@mail/utils/common/misc";

import { rpc } from "@web/core/network/rpc";
import { patch } from "@web/core/utils/patch";

import { sqxChatterPrefs } from "../core/preferences";
import { sqxGroupReplies } from "../core/threads";

patch(Thread.prototype, {
    setup() {
        super.setup(...arguments);
        this.sqxPinnedMessages = Record.many("Message", {
            sort: (a, b) => compareDatetime(b.pinned_at, a.pinned_at) || b.id - a.id,
        });
        /** Newest message id seen by the user on the previous visit, 0 when unknown. */
        this.sqxLastSeenMessageId = Record.attr(0);
    },

    /** True for the chatter of a record, as opposed to Discuss. */
    get sqxIsChatter() {
        return Boolean(this.id) && !["discuss.channel", "mail.box"].includes(this.model);
    },

    /** Replies grouped under the message they answer, among the loaded messages. */
    get sqxThreads() {
        return sqxGroupReplies(this.messages);
    },

    /** True when the chatter of this record shows replies below their message. */
    get sqxIsThreaded() {
        return this.sqxIsChatter && sqxChatterPrefs.threaded;
    },

    async fetchMessagesData({ after, around, before } = {}) {
        if (!this.sqxIsChatter || !sqxChatterPrefs.hideLogs) {
            return super.fetchMessagesData(...arguments);
        }
        // Same request as the standard one, without the system logs.
        return await rpc(this.getFetchRoute(), {
            ...this.getFetchParams(),
            limit: !around && around !== 0 ? this.store.FETCH_LIMIT : this.store.FETCH_LIMIT * 2,
            after,
            around,
            before,
            sqx_filters: { exclude_logs: true },
        });
    },

    async post(body, postData = {}, extraData = {}) {
        if (!this.sqxIsChatter || !postData.parentId) {
            return super.post(...arguments);
        }
        // Only the Reply action of the chatter sets a parent: flag the message
        // as a reply, since Odoo gives a parent to every chatter message.
        return super.post(body, postData, {
            ...extraData,
            context: { ...extraData.context, sqx_chatter_reply: true },
        });
    },

    /** Reloads the newest messages, after a change of what the chatter shows. */
    async sqxReloadMessages() {
        this.messages = [];
        this.isLoaded = false;
        this.loadOlder = false;
        this.loadNewer = false;
        await this.fetchNewMessages();
    },
});
