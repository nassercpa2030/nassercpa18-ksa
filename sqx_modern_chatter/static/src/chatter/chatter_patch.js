import { Chatter } from "@mail/chatter/web_portal/chatter";
import { MessageCardList } from "@mail/core/common/message_card_list";

import { useMessageToReplyTo } from "@mail/utils/common/hooks";

import { onWillUnmount, useEffect, useState } from "@odoo/owl";

import { DropdownItem } from "@web/core/dropdown/dropdown_item";
import { _t } from "@web/core/l10n/translation";
import { localization } from "@web/core/l10n/localization";
import { download } from "@web/core/network/download";
import { rpc } from "@web/core/network/rpc";
import { patch } from "@web/core/utils/patch";

import {
    SqxChatterFilterBar,
    sqxActiveFilterCount,
    sqxHasActiveFilters,
} from "../components/filter_bar";
import {
    sqxChatterPrefs,
    sqxCollapsedRecords,
    sqxIsCollapsed,
    sqxSaveChatterPrefs,
    sqxSetCollapsed,
} from "../core/preferences";

const MIN_WIDTH = 300;

// Loaded after the mail web patch of the chatter, which adds the search.
import "@mail/chatter/web/chatter_patch";

Object.assign(Chatter.components, { DropdownItem, MessageCardList, SqxChatterFilterBar });

patch(Chatter.prototype, {
    setup() {
        super.setup(...arguments);
        Object.assign(this.state, {
            sqxFilterOpen: false,
            sqxFullscreen: false,
            sqxShowPinned: true,
        });
        this.sqxPrefs = useState(sqxChatterPrefs);
        this.sqxCollapsedRecords = useState(sqxCollapsedRecords);
        this.sqxMessageToReplyTo = useMessageToReplyTo();
        this.sqxPositions = [
            { id: "auto", label: _t("Automatic") },
            { id: "side", label: _t("On the side") },
            { id: "bottom", label: _t("Below the form") },
        ];
        onWillUnmount(() => this.sqxSetFullscreen(false));
        this.sqxSetupFilteredSearch();
        useEffect(
            (threadId) => {
                if (threadId) {
                    this.sqxMarkVisited(this.state.thread);
                }
            },
            () => [this.state.thread?.id]
        );
    },

    get childSubEnv() {
        return Object.assign(super.childSubEnv, {
            sqxHasActivities: this.props.has_activities,
            sqxReplyTo: (message) => this.sqxReplyTo(message),
        });
    },

    /** Opens the composer of the chatter as a reply to the message. */
    sqxReplyTo(message) {
        this.closeSearch();
        this.state.composerType = message.is_note ? "note" : "message";
        Object.assign(this.sqxMessageToReplyTo, { message, thread: this.state.thread });
    },

    get requestList() {
        return [...super.requestList, "sqxPinnedMessages"];
    },

    get sqxFilters() {
        return this.messageSearch.sqxFilters;
    },

    get sqxFiltersActive() {
        return sqxHasActiveFilters(this.messageSearch.sqxFilters);
    },

    /** Number of filters in use, the search term included, shown on the search button. */
    get sqxActiveFilterCount() {
        return (
            sqxActiveFilterCount(this.messageSearch.sqxFilters) +
            (this.messageSearch.searchTerm ? 1 : 0)
        );
    },

    get sqxCollapsed() {
        const thread = this.state.thread;
        return sqxIsCollapsed(this.sqxPrefs, this.sqxCollapsedRecords, thread?.model, thread?.id);
    },

    /** Collapsing per record needs a saved record. */
    get sqxCanCollapse() {
        return !this.sqxPrefs.collapsePerRecord || Boolean(this.state.thread?.id);
    },

    get sqxPinnedMessages() {
        return this.state.thread?.sqxPinnedMessages ?? [];
    },

    /**
     * The chatter of a record runs the search and the filters on the same
     * route, with or without a search term: the server then searches more
     * places than the standard search, see _sqx_full_text_domain.
     */
    sqxSetupFilteredSearch() {
        const messageSearch = this.messageSearch;
        const nativeSearch = messageSearch.search;
        const store = this.store;
        let lastRequest = 0;
        Object.assign(messageSearch, {
            sqxFilters: {},
            async search(before = false) {
                const thread = this.thread;
                if (!thread?.sqxIsChatter) {
                    return nativeSearch.call(this, before);
                }
                if (!this.searchTerm && !sqxHasActiveFilters(this.sqxFilters)) {
                    lastRequest++;
                    this.clear();
                    return;
                }
                const request = ++lastRequest;
                this.searching = true;
                const { count, data, messages } = await rpc(thread.getFetchRoute(), {
                    ...thread.getFetchParams(),
                    // Sent as typed: the server compares it with the text of
                    // the messages, not with their HTML.
                    search_term: this.searchTerm || undefined,
                    before,
                    sqx_filters: this.sqxFilters,
                });
                if (request !== lastRequest || !thread.eq(this.thread)) {
                    return;
                }
                store.insert(data, { html: true });
                const found = store.Message.insert(messages);
                this.count = count;
                this.loadMore = messages.length === store.FETCH_LIMIT;
                this.messages = before ? [...this.messages, ...found] : found;
                this.searched = true;
                this.searching = false;
            },
        });
    },

    /** Resets the search and every filter, and closes the search bar. */
    closeSearch() {
        if (this.messageSearch) {
            this.messageSearch.sqxFilters = {};
        }
        this.state.sqxFilterOpen = false;
        return super.closeSearch(...arguments);
    },

    /** The search button opens the search and the filters, instead of the standard search. */
    onClickSearch() {
        if (this.state.sqxFilterOpen) {
            this.sqxCloseSearchBar();
            return;
        }
        this.state.composerType = false;
        this.state.sqxFilterOpen = true;
    },

    /** Closes the search bar: the tab of the message type stays, as it is still shown. */
    sqxCloseSearchBar() {
        const { type } = this.messageSearch.sqxFilters;
        this.state.sqxFilterOpen = false;
        this.sqxApplyFilters(type && type !== "all" ? { type } : {}, { clearSearch: true });
    },

    sqxRunSearch() {
        if (sqxHasActiveFilters(this.messageSearch.sqxFilters) || this.messageSearch.searchTerm) {
            this.messageSearch.search();
        } else {
            this.messageSearch.clear();
        }
    },

    /**
     * @param {Object} filters
     * @param {Object} [options]
     * @param {boolean} [options.clearSearch] also clears the search term
     */
    sqxApplyFilters(filters, { clearSearch = false } = {}) {
        this.messageSearch.sqxFilters = filters;
        if (clearSearch) {
            this.messageSearch.searchTerm = undefined;
        }
        this.sqxRunSearch();
    },

    /** @param {string} searchTerm */
    sqxSearch(searchTerm) {
        this.messageSearch.searchTerm = searchTerm || undefined;
        this.sqxRunSearch();
    },

    sqxTogglePinned() {
        this.state.sqxShowPinned = !this.state.sqxShowPinned;
    },

    async sqxMarkVisited(thread) {
        try {
            const visit = await rpc(
                "/sqx_modern_chatter/thread/visit",
                { thread_model: thread.model, thread_id: thread.id },
                { silent: true }
            );
            thread.sqxLastSeenMessageId = visit.last_message_id;
            this.sqxCollapsedRecords[`${thread.model},${thread.id}`] = visit.collapsed;
        } catch {
            // Only the "new" markers depend on it.
            thread.sqxLastSeenMessageId = 0;
        }
    },

    get sqxThreadOrder() {
        return this.sqxPrefs.oldestFirst ? "asc" : "desc";
    },

    sqxSetPosition(position) {
        sqxSaveChatterPrefs({ position, collapsed: false });
    },

    async sqxToggleHideLogs() {
        await sqxSaveChatterPrefs({ hideLogs: !this.sqxPrefs.hideLogs });
        await this.state.thread?.sqxReloadMessages();
    },

    sqxToggleThreads() {
        sqxSaveChatterPrefs({ threaded: !this.sqxPrefs.threaded });
    },

    sqxToggleOrder() {
        sqxSaveChatterPrefs({ oldestFirst: !this.sqxPrefs.oldestFirst });
    },

    sqxCollapse() {
        this.sqxSetFullscreen(false);
        sqxSetCollapsed(this.state.thread.model, this.state.thread.id, true);
    },

    sqxExpand() {
        sqxSetCollapsed(this.state.thread.model, this.state.thread.id, false);
    },

    sqxToggleCollapsePerRecord() {
        sqxSaveChatterPrefs({ collapsePerRecord: !this.sqxPrefs.collapsePerRecord, collapsed: false });
    },

    /** Hides the form so that the chatter takes the whole view. */
    sqxSetFullscreen(fullscreen) {
        this.state.sqxFullscreen = fullscreen;
        const form = this.rootRef.el?.closest(".o_form_renderer");
        form?.classList.toggle("o-sqx-chatterFullscreen", fullscreen);
    },

    sqxToggleFullscreen() {
        this.sqxSetFullscreen(!this.state.sqxFullscreen);
    },

    sqxResetWidth() {
        sqxSaveChatterPrefs({ width: 0 });
    },

    /** @param {PointerEvent} ev */
    sqxStartResize(ev) {
        const container = this.rootRef.el?.closest(".o-mail-Form-chatter");
        if (!container) {
            return;
        }
        ev.preventDefault();
        const isRtl = localization.direction === "rtl";
        const startX = ev.clientX;
        const startWidth = container.getBoundingClientRect().width;
        const maxWidth = Math.max(MIN_WIDTH, window.innerWidth - 400);
        let width = startWidth;
        const onMove = (moveEv) => {
            const delta = isRtl ? moveEv.clientX - startX : startX - moveEv.clientX;
            width = Math.min(Math.max(startWidth + delta, MIN_WIDTH), maxWidth);
            container.style.width = `${width}px`;
            container.style.flexGrow = "0";
        };
        const onUp = () => {
            window.removeEventListener("pointermove", onMove);
            window.removeEventListener("pointerup", onUp);
            document.body.classList.remove("o-sqx-chatterResizing");
            if (width !== startWidth) {
                sqxSaveChatterPrefs({ width: Math.round(width) });
            }
        };
        document.body.classList.add("o-sqx-chatterResizing");
        window.addEventListener("pointermove", onMove);
        window.addEventListener("pointerup", onUp);
    },

    /** The chatter as CSV, with the filters and the search term on screen. */
    sqxExport() {
        const thread = this.state.thread;
        const filters = { ...this.messageSearch.sqxFilters };
        if (this.sqxPrefs.hideLogs && !filters.type) {
            filters.exclude_logs = true;
        }
        return download({
            url: "/sqx_modern_chatter/thread/export",
            data: {
                thread_model: thread.model,
                thread_id: thread.id,
                filters: JSON.stringify(filters),
                search_term: this.messageSearch.searchTerm || "",
            },
        });
    },

    sqxDownloadAll() {
        const name = (this.state.thread.displayName || "attachments").replace(/[\\/:*?"<>|]+/g, "_");
        return download({
            data: {
                file_ids: this.attachments.map((attachment) => attachment.id),
                zip_name: `${name}.zip`,
            },
            url: "/mail/attachment/zip",
        });
    },
});
