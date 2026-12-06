import { Message } from "@mail/core/common/message_model";
import { Record } from "@mail/core/common/record";

import { _t } from "@web/core/l10n/translation";
import { formatDate, serializeDate } from "@web/core/l10n/dates";
import { rpc } from "@web/core/network/rpc";
import { patch } from "@web/core/utils/patch";

patch(Message.prototype, {
    setup() {
        super.setup(...arguments);
        /** The replies below this message are hidden. */
        this.sqxRepliesCollapsed = Record.attr(false);
        /** The message this one answers, when posted with the Reply action. */
        this.sqx_reply_to_id = Record.one("Message");
    },

    /** True for a message of a record chatter, as opposed to Discuss. */
    get sqxIsChatterMessage() {
        return Boolean(
            this.thread?.id &&
                !["discuss.channel", "mail.box"].includes(this.thread.model) &&
                this.persistent &&
                this.message_type !== "user_notification"
        );
    },

    pin() {
        if (!this.sqxIsChatterMessage) {
            return super.pin(...arguments);
        }
        return this.sqxSetPinned(!this.pinned_at);
    },

    unpin() {
        if (!this.sqxIsChatterMessage) {
            return super.unpin(...arguments);
        }
        return this.sqxSetPinned(false);
    },

    async sqxSetPinned(pinned) {
        const data = await rpc("/sqx_modern_chatter/message/pin", {
            message_id: this.id,
            pinned,
        });
        this.store.insert(data);
        if (this.pinned_at) {
            this.thread.sqxPinnedMessages.add(this);
        } else {
            this.thread.sqxPinnedMessages.delete(this);
        }
    },

    /** @param {luxon.DateTime} date */
    async sqxRemind(date) {
        await rpc("/sqx_modern_chatter/message/remind", {
            message_id: this.id,
            date_deadline: serializeDate(date),
        });
        this.store.env.services.notification.add(
            _t("Reminder set for %(date)s.", { date: formatDate(date) }),
            { type: "success" }
        );
        await this.thread.fetchData(["activities"]);
    },
});
