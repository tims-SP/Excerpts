import { App, ButtonComponent, Modal, TextComponent } from "obsidian";
import { PageFilter } from "./page-config";

function field(root: HTMLElement, labelText: string, placeholder: string, value: string): HTMLInputElement {
  const wrap = root.createDiv({ cls: "ex-save-page-field" });
  const label = wrap.createEl("label", { text: labelText, cls: "ex-save-page-label" });
  const input = new TextComponent(wrap).setPlaceholder(placeholder).setValue(value).inputEl;
  input.classList.add("ex-save-page-input");
  input.id = "ex-page-field-" + Math.random().toString(36).slice(2);
  label.htmlFor = input.id;
  return input;
}

/** Edits only the saved filter payload; file identity and path are owned by the caller. */
export class EditPageFilterModal extends Modal {
  private saving = false;
  constructor(app: App, private readonly initial: PageFilter,
    private readonly onSave: (filter: PageFilter) => Promise<void>) { super(app); }
  onOpen(): void {
    this.modalEl.addClass("ex-save-page-modal");
    this.contentEl.empty();
    const title = this.contentEl.createEl("h2", { text: "编辑摘录页筛选", cls: "ex-save-page-title" });
    const subtitle = this.contentEl.createEl("p", {
      text: "只修改标签和搜索词，不会更改文件名或位置", cls: "ex-save-page-description"
    });
    const tag = field(this.contentEl, "标签", "留空表示不过滤标签", this.initial.tag);
    const query = field(this.contentEl, "搜索词", "输入要匹配的内容", this.initial.query);
    const hint = this.contentEl.createDiv({ cls: "ex-save-page-hint" });
    hint.setAttribute("role", "status");
    const footer = this.contentEl.createDiv({ cls: "ex-save-page-footer" });
    const cancelControl = new ButtonComponent(footer).setButtonText("取消");
    const cancel = cancelControl.buttonEl;
    cancel.classList.add("ex-save-page-cancel");
    cancelControl.onClick(() => { if (!this.saving) this.close(); });
    const saveControl = new ButtonComponent(footer).setButtonText("保存").setCta();
    const save = saveControl.buttonEl;
    save.classList.add("ex-save-page-submit");
    const validate = (): string | null => {
      if (tag.value !== tag.value.trim()) return "标签不能包含首尾空格";
      if (tag.value.length > 120) return "标签最多 120 个字符";
      if (query.value.length > 500) return "搜索词最多 500 个字符";
      return null;
    };
    const refresh = () => {
      const error = validate();
      hint.textContent = error ?? "仅保存筛选配置";
      hint.classList.toggle("ex-is-error", Boolean(error));
      save.disabled = this.saving || Boolean(error);
    };
    const commit = async () => {
      if (this.saving) return;
      const error = validate();
      if (error) { refresh(); return; }
      this.saving = true;
      save.disabled = true; cancel.disabled = true; tag.disabled = true; query.disabled = true;
      save.textContent = "保存中…";
      try {
        await this.onSave({ tag: tag.value, query: query.value });
        this.close();
      } catch (reason) {
        hint.textContent = reason instanceof Error ? reason.message : String(reason);
        hint.classList.add("ex-is-error");
      } finally {
        this.saving = false;
        tag.disabled = false; query.disabled = false; cancel.disabled = false;
        save.textContent = "保存";
        if (this.contentEl.isConnected) refresh();
      }
    };
    tag.addEventListener("input", refresh);
    query.addEventListener("input", refresh);
    query.addEventListener("keydown", event => {
      if (event.key === "Enter" && !event.isComposing) { event.preventDefault(); void commit(); }
    });
    saveControl.onClick(() => void commit());
    void title; void subtitle;
    tag.focus();
  }
}

/** A one-field operation dialog used for either rename OR move, never both. */
export class PageTextModal extends Modal {
  private saving = false;
  constructor(app: App, private readonly titleText: string, private readonly labelText: string,
    private readonly placeholder: string, private readonly initialValue: string,
    private readonly hintText: string, private readonly validate: (value: string) => string | null,
    private readonly onSave: (value: string) => Promise<void>) { super(app); }
  onOpen(): void {
    this.modalEl.addClass("ex-save-page-modal");
    this.contentEl.empty();
    this.contentEl.createEl("h2", { text: this.titleText, cls: "ex-save-page-title" });
    const input = field(this.contentEl, this.labelText, this.placeholder, this.initialValue);
    const hint = this.contentEl.createDiv({ cls: "ex-save-page-hint" });
    hint.setAttribute("role", "status");
    const footer = this.contentEl.createDiv({ cls: "ex-save-page-footer" });
    const cancelControl = new ButtonComponent(footer).setButtonText("取消");
    const cancel = cancelControl.buttonEl;
    cancel.classList.add("ex-save-page-cancel");
    cancelControl.onClick(() => { if (!this.saving) this.close(); });
    const saveControl = new ButtonComponent(footer).setButtonText("保存").setCta();
    const save = saveControl.buttonEl;
    save.classList.add("ex-save-page-submit");
    const refresh = () => {
      const error = this.validate(input.value);
      hint.textContent = error ?? this.hintText;
      hint.classList.toggle("ex-is-error", Boolean(error));
      save.disabled = this.saving || Boolean(error);
    };
    const commit = async () => {
      if (this.saving) return;
      if (this.validate(input.value)) { refresh(); return; }
      this.saving = true;
      save.disabled = true; cancel.disabled = true; input.disabled = true;
      save.textContent = "处理中…";
      try {
        await this.onSave(input.value);
        this.close();
      } catch (reason) {
        hint.textContent = reason instanceof Error ? reason.message : String(reason);
        hint.classList.add("ex-is-error");
      } finally {
        this.saving = false;
        input.disabled = false; cancel.disabled = false;
        save.textContent = "保存";
        if (this.contentEl.isConnected) refresh();
      }
    };
    input.addEventListener("input", refresh);
    input.addEventListener("keydown", event => {
      if (event.key === "Enter" && !event.isComposing) { event.preventDefault(); void commit(); }
    });
    saveControl.onClick(() => void commit());
    refresh();
    input.focus();
    input.select();
  }
}
