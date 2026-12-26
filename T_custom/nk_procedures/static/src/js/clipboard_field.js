/** @odoo-module **/
import { registry } from "@web/core/registry";
import { Many2ManyBinaryField, many2ManyBinaryField } from "@web/views/fields/many2many_binary/many2many_binary_field";
import { useService } from "@web/core/utils/hooks";

class GuideClipboardField extends Many2ManyBinaryField {
    static template = "nk_procedures.ClipboardField";
    setup() {
        super.setup();
        this.guideNotification = useService("notification");
    }
    guidePaste(ev) {
        if (this.props.readonly) return;
        const files = Array.from(ev.clipboardData?.items || [])
            .filter(item => item.kind === "file" && item.type.startsWith("image/"))
            .map(item => item.getAsFile()).filter(Boolean);
        if (!files.length) return;
        ev.preventDefault();
        ev.stopPropagation();
        this.guideTransfer(ev.currentTarget, files, true);
    }
    guideDrag(ev) {
        if (!this.props.readonly) ev.preventDefault();
    }
    guideDrop(ev) {
        if (this.props.readonly) return;
        ev.preventDefault();
        ev.stopPropagation();
        this.guideTransfer(ev.currentTarget, Array.from(ev.dataTransfer?.files || []), false);
    }
    guideTransfer(root, files, rename) {
        if (!files.length) return;
        const input = root.querySelector('input[type="file"]');
        if (!input || input.disabled) {
            this.guideNotification.add("تعذر الوصول إلى أداة رفع الملفات. استخدم زر اختيار الملفات.", {type: "warning"});
            return;
        }
        try {
            const transfer = new DataTransfer();
            files.forEach((file, index) => {
                const ext = ({"image/png":"png","image/jpeg":"jpg","image/webp":"webp","image/gif":"gif"})[file.type] || "png";
                transfer.items.add(rename ? new File([file], "Screenshot-" + Date.now() + "-" + (index + 1) + "." + ext, {type: file.type}) : file);
            });
            input.files = transfer.files;
            input.dispatchEvent(new Event("change", {bubbles: true}));
        } catch (error) {
            this.guideNotification.add("تعذر لصق الملفات. استخدم زر اختيار الملفات.", {type: "warning"});
        }
    }
}
registry.category("fields").add("nk_guide_clipboard", {...many2ManyBinaryField, component: GuideClipboardField});
