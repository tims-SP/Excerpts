import { App, Notice, PluginSettingTab, Setting, ToggleComponent, DropdownComponent, ButtonComponent } from "obsidian";
import type ExcerptsPlugin from "./main";
import { SCAN_BATCH_SIZES, LIST_BATCH_SIZES, validateRelativePath } from "./model";
import { parsePageFilter, pageNameError } from "./page-config";
import { EditPageFilterModal, PageTextModal } from "./page-management-modal";
export class ExcerptsSettingTab extends PluginSettingTab {
  private scopeToggle: ToggleComponent | null = null;
  private batchDropdown: DropdownComponent | null = null;
  private listModeDropdown: DropdownComponent | null = null;
  private listBatchDropdown: DropdownComponent | null = null;
  private homeButtons: ButtonComponent[] = [];
  private busyHint: HTMLElement | null = null;
  syncBusy(): void {
    const busy = !this.plugin.canOpenHome();
    this.scopeToggle?.setDisabled(busy);
    this.batchDropdown?.setDisabled(busy);
    this.listModeDropdown?.setDisabled(busy);
    this.listBatchDropdown?.setDisabled(busy);
    for (const button of this.homeButtons) button.setDisabled(busy);
    if (this.busyHint) this.busyHint.hidden = !busy;
  }
  private canOpen(): boolean {
    if (this.plugin.canOpenHome()) return true;
    new Notice("另一项摘录操作尚未完成，请结束后再打开摘录页");
    return false;
  }
  private async editPage(file: import("obsidian").TFile): Promise<void> {
    const raw = await this.app.vault.read(file);
    const filter = parsePageFilter(raw);
    if (!filter) throw new Error("该文件是空白首页配置，不能作为已保存筛选页编辑");
    new EditPageFilterModal(this.app, filter, async updated => {
      await this.plugin.updateSavedPage(file.path, raw, updated);
      new Notice("摘录页筛选已更新");
      this.display();
    }).open();
  }
  constructor(app: App, private plugin: ExcerptsPlugin) { super(app, plugin); }
  display(): void {
    const root = this.containerEl;
    root.empty();
    root.classList.add("ex-settings-root");
    this.scopeToggle = null;
    this.batchDropdown = null;
    this.listModeDropdown = null;
    this.listBatchDropdown = null;
    this.homeButtons = [];
    this.busyHint = null;
    root.createEl("h2", { text: "摘录 · Excerpts" });
    root.createEl("p", { text: "首页.excerpts 是主入口；其他 .excerpts 文件可保存独立筛选，摘录内容仍是普通 Markdown。" });
    root.createEl("h3", { text: "首页入口" });
    this.busyHint = root.createEl("p", { text:
      "另一项摘录操作尚未完成。请先结束当前操作，再创建或打开摘录页。" });
    this.busyHint.classList.add("ex-settings-busy-hint");
    this.busyHint.hidden = true;
    let folder = "";
    new Setting(root).setName("创建首页文件")
      .setDesc("在 Vault 内指定文件夹，创建空白首页.excerpts。已有文件不会被覆盖。")
      .addText(t => t.setPlaceholder("笔记/摘录").onChange((v: string) => { folder = v; }))
      .addButton(b => {
        this.homeButtons.push(b);
        b.setCta().setButtonText("创建并打开").onClick(async () => {
          b.setButtonText("创建中…");
          try {
            const result = await this.plugin.createAndOpenHome(folder);
            if (result.openError)
              new Notice("首页文件已保留，但打开失败。请从设置页重新打开。" + message(result.openError));
            this.display();
          } catch (error) {
            new Notice(message(error));
          } finally {
            b.setButtonText("创建并打开");
            this.syncBusy();
          }
        });
      });
    root.querySelector<HTMLInputElement>(".setting-item-control input[type='text']")
      ?.parentElement?.setAttribute("data-home-file-control", "true");
    const files = this.plugin.getHomeFiles();
    const homes = files.filter(file => file.basename === "首页" ||
      file.path === this.plugin.settings.defaultHome);
    const pages = files.filter(file => !homes.includes(file));
    if (!homes.length) root.createEl("p", { text: "尚无 首页.excerpts，请在上方创建。" });
    for (const file of homes) {
      new Setting(root).setName(file.path)
        .setDesc(file.path === this.plugin.settings.defaultHome ? "默认首页" : "全部摘录入口")
        .addButton(b => {
          this.homeButtons.push(b);
          b.setButtonText("打开").onClick(() => {
            if (!this.canOpen()) return;
            void this.plugin.openHome(file.path).catch(error => new Notice(message(error)));
          });
        });
    }
    if (pages.length) {
      root.createEl("h3", { text: "已保存的摘录页" });
      for (const file of pages) {
        new Setting(root).setName(file.basename)
          .setDesc(file.path)
          .addButton(b => {
            this.homeButtons.push(b);
            b.setButtonText("打开").onClick(() => {
              if (!this.canOpen()) return;
              void this.plugin.openHome(file.path).catch(error => new Notice(message(error)));
            });
          });
        new Setting(root).setName("编辑筛选").setDesc(file.basename)
          .addButton(b => {
            this.homeButtons.push(b);
            b.setButtonText("编辑").onClick(() => {
              if (!this.canOpen()) return;
              void this.editPage(file).catch(error => new Notice(message(error)));
            });
          });
        new Setting(root).setName("重命名摘录页").setDesc(file.basename)
          .addButton(b => {
            this.homeButtons.push(b);
            b.setButtonText("重命名").onClick(() => {
              if (!this.canOpen()) return;
              new PageTextModal(this.app, "重命名摘录页", "新名称", "页面名称",
                file.basename, "只修改文件名，不改变筛选配置",
                value => pageNameError(value.trim()),
                async value => {
                  await this.plugin.renameSavedPage(file.path, value);
                  new Notice("摘录页已重命名");
                  this.display();
                }).open();
            });
          });
        new Setting(root).setName("移动摘录页").setDesc(file.basename)
          .addButton(b => {
            this.homeButtons.push(b);
            b.setButtonText("移动").onClick(() => {
              if (!this.canOpen()) return;
              const folder = file.parent?.path ?? "";
              new PageTextModal(this.app, "移动摘录页", "目标文件夹", "留空表示 Vault 根目录",
                folder === "/" ? "" : folder, "只改变文件位置，不修改筛选配置",
                value => {
                  if (!value.trim()) return null;
                  try { validateRelativePath(value); return null; }
                  catch (error) { return message(error); }
                },
                async value => {
                  await this.plugin.moveSavedPage(file.path, value);
                  new Notice("摘录页已移动");
                  this.display();
                }).open();
            });
          });
      }
    }
    root.createEl("h3", { text: "文件范围" });
    new Setting(root).setName("包含子文件夹")
      .setDesc("包含首页所在目录下子文件夹中的 Markdown 文件。")
      .addToggle(t => {
        this.scopeToggle = t;
        t.setValue(this.plugin.settings.recursive).onChange(async (v: boolean) => {
          if (!this.plugin.canOpenHome()) {
            t.setValue(this.plugin.settings.recursive);
            new Notice("摘录操作尚未完成，请稍后修改文件范围");
            return;
          }
          const previous = this.plugin.settings.recursive;
          if (previous === v) return;
          this.plugin.settings.recursive = v;
          this.plugin.markAllStale(); // Invalidate synchronously, before the first await.
          try {
            await this.plugin.saveSettings();
            new Notice("文件范围已更新，请在摘录首页手动刷新");
          } catch (error) {
            this.plugin.settings.recursive = previous;
            t.setValue(previous);
            new Notice("文件范围保存失败：" + message(error));
          } finally {
            // Any explicit scan that ran during persistence must also be considered stale.
            this.plugin.markAllStale();
          }
        });
      });
    new Setting(root).setName("每批扫描数量")
      .setDesc("每处理一批 Markdown 文件后让出主线程。默认 64 个，下次扫描生效。")
      .addDropdown(dropdown => {
        this.batchDropdown = dropdown;
        for (const size of SCAN_BATCH_SIZES) dropdown.addOption(String(size), size + " 个");
        dropdown.setValue(String(this.plugin.settings.scanBatchSize))
          .onChange(async value => {
            if (!this.plugin.canOpenHome()) {
              dropdown.setValue(String(this.plugin.settings.scanBatchSize));
              new Notice("摘录操作尚未完成，请稍后修改扫描设置");
              return;
            }
            const size = Number(value);
            if (!SCAN_BATCH_SIZES.some(option => option === size)) return;
            this.plugin.settings.scanBatchSize = size;
            await this.plugin.saveSettings();
          });
      });
    root.createEl("h3", { text: "列表加载" });
    const fixedBox = root.createDiv();
    fixedBox.hidden = this.plugin.settings.listBatchMode !== "fixed";
    new Setting(root).setName("预取批次").setDesc("按实际视口和卡片高度自动调整，或固定每批处理数量。")
      .addDropdown(dropdown => {
        this.listModeDropdown = dropdown;
        dropdown.addOption("auto", "自动适应屏幕").addOption("fixed", "固定数量");
        dropdown.setValue(this.plugin.settings.listBatchMode).onChange(async value => {
          if (!this.plugin.canOpenHome()) {
            dropdown.setValue(this.plugin.settings.listBatchMode);
            new Notice("摘录操作尚未完成，请稍后修改列表设置");
            return;
          }
          this.plugin.settings.listBatchMode = value === "fixed" ? "fixed" : "auto";
          fixedBox.hidden = this.plugin.settings.listBatchMode !== "fixed";
          await this.plugin.saveSettings();
        });
      });
    new Setting(fixedBox).setName("固定批次大小")
      .setDesc("只限制预取的缓冲卡片数量，不截断可视区域。")
      .addDropdown(dropdown => {
        this.listBatchDropdown = dropdown;
        for (const size of LIST_BATCH_SIZES) dropdown.addOption(String(size), size + " 条");
        dropdown.setValue(String(this.plugin.settings.listBatchSize)).onChange(async value => {
          if (!this.plugin.canOpenHome()) {
            dropdown.setValue(String(this.plugin.settings.listBatchSize));
            new Notice("摘录操作尚未完成，请稍后修改列表设置");
            return;
          }
          const size = Number(value);
          if (!LIST_BATCH_SIZES.some(option => option === size)) return;
          this.plugin.settings.listBatchSize = size;
          await this.plugin.saveSettings();
        });
      });
    this.syncBusy();
  }
}
function message(value: unknown): string { return value instanceof Error ? value.message : String(value); }
