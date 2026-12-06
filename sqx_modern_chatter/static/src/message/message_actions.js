import { messageActionsRegistry } from "@mail/core/common/message_actions";

import { _t } from "@web/core/l10n/translation";

import { SqxRemindDialog } from "../components/remind_dialog";

function canActOnChatterMessage(component) {
    const thread = component.props.thread;
    return Boolean(
        component.env.inChatter &&
            !component.env.messageCard &&
            component.props.message.sqxIsChatterMessage &&
            thread?.canPostMessage
    );
}

function canScheduleOnChatterMessage(component) {
    return canActOnChatterMessage(component) && component.env.sqxHasActivities;
}

messageActionsRegistry
    .add("sqx-pin", {
        condition: canActOnChatterMessage,
        icon: (component) =>
            component.props.message.pinned_at
                ? "fa fa-thumb-tack o-sqx-Message-pinned"
                : "fa fa-thumb-tack",
        title: (component) => (component.props.message.pinned_at ? _t("Unpin") : _t("Pin")),
        onClick: (component) => component.props.message.pin(),
        sequence: 65,
    })
    .add("sqx-remind", {
        condition: canScheduleOnChatterMessage,
        icon: "fa fa-bell-o",
        title: _t("Remind me"),
        onClick: (component) =>
            component.env.services.dialog.add(SqxRemindDialog, {
                message: component.props.message,
            }),
        sequence: 66,
    })
    .add("sqx-activity", {
        condition: canScheduleOnChatterMessage,
        icon: "fa fa-calendar-plus-o",
        title: _t("Create an activity"),
        onClick: (component) => {
            const thread = component.props.thread;
            return component.env.services.action.doAction(
                {
                    type: "ir.actions.act_window",
                    name: _t("Schedule Activity"),
                    res_model: "mail.activity.schedule",
                    views: [[false, "form"]],
                    target: "new",
                    context: {
                        active_model: thread.model,
                        active_ids: [thread.id],
                        active_id: thread.id,
                        default_note: component.props.message.body,
                    },
                },
                { onClose: () => thread.fetchData(["activities"]) }
            );
        },
        sequence: 67,
    });

messageActionsRegistry.add("sqx-reply", {
    condition: (component) =>
        canActOnChatterMessage(component) &&
        component.props.message.message_type !== "notification" &&
        Boolean(component.env.sqxReplyTo),
    icon: "fa fa-reply",
    title: _t("Reply"),
    onClick: (component) => component.env.sqxReplyTo(component.props.message),
    sequence: 21,
});
