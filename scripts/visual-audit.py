"""Visual-state inventory and geometry guardrails for the compiled Excerpts plugin.

This is a browser-based mock of Obsidian's WebView, not a real mobile client.
Screenshots are review artifacts; assertions are mandatory CI gates. No automatic
baseline update is permitted. Business behavior is never patched for these tests.
"""
import hashlib
import os
import json
import struct
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "artifacts" / "visual"
OUT.mkdir(parents=True, exist_ok=True)
fixture = (ROOT / "tests/fixtures/preview-template.html").read_text(encoding="utf-8")
css = (ROOT / "styles.css").read_text(encoding="utf-8")
bundle = (ROOT / "main.js").read_text(encoding="utf-8")
assert fixture.count("/*__EXCERPTS_CSS__*/") == 1
assert fixture.count("/*__EXCERPTS_BUNDLE__*/") == 1
html = fixture.replace("/*__EXCERPTS_CSS__*/", css).replace(
    "/*__EXCERPTS_BUNDLE__*/", bundle)

# Every independently visible control family is inventoried by a real runtime
# locator, not by a manually fabricated picture of the component.
REQUIRED = {
    "page-header": ".ex-header",
    "scan-status": ".ex-scan-status",
    "composer": ".ex-composer",
    "composer-input": ".ex-compose-text",
    "composer-toolbar": ".ex-compose-actions",
    "composer-tags": ".ex-capture-tags",
    "composer-tag-picker": ".ex-capture-tags .ex-tag-picker",
    "composer-save": ".ex-compose-actions > .ex-btn-primary",
    "composer-edit-document": ".ex-open-editor",
    "calendar-panel": ".excerpts-root .ex-calendar-shell",
    "calendar-back": ".excerpts-root .ex-calendar-back",
    "calendar-warning": ".excerpts-root .ex-calendar-warning:not([hidden])",
    "calendar-grid": ".ex-calendar-shell",
    "calendar-months": ".ex-calendar-mobile",
    "calendar-desktop": ".ex-calendar-layout",
    "calendar-selected": ".ex-calendar-selected",
    "list-toolbar": ".ex-toolbar:not(.ex-selection-toolbar)",
    "list-search": ".ex-search-wrap",
    "list-filter": ".ex-filter-tags",
    "list-menu": ".menu",
    "native-tag-picker": ".native-fuzzy",
    "date-rail": ".ex-day-rail",
    "card": ".ex-card",
    "card-content": ".ex-card .ex-quote",
    "card-sections": ".ex-card .ex-extras",
    "card-tags": ".ex-card .ex-chips",
    "card-footer": ".ex-card .ex-card-footer",
    "card-menu": ".ex-card .ex-card-options",
    "card-section-open": ".ex-card .ex-group-body:not([hidden])",
    "card-tag-editor": ".ex-card .ex-tag-editor:not([hidden])",
    "card-tag-search": ".ex-card .ex-tag-search",
    "card-tag-options": ".ex-card .ex-tag-suggestions",
    "card-tag-actions": ".ex-card .ex-tag-editor-actions",
    "selection-toolbar": ".ex-selection-toolbar:not([hidden])",
    "selection-card": ".ex-card[role='checkbox']",
    "delete-single-dialog": ".ex-delete-modal .modal-content",
    "delete-bulk-dialog": ".ex-delete-modal .modal-content",
    "saved-filter-dialog": ".ex-save-page-modal .modal-content",
    "saved-filter-error": ".ex-save-page-hint.ex-is-error",
    "empty-results": ".ex-empty",
    "settings": ".ex-settings-fixture",
    "folder-view": ".ex-folder-fixture .excerpts-root",
    "invalid-page": ".ex-page-hint:not([hidden])",
    "recovery-action": ".ex-page-hint .ex-recovery-action:not([hidden])",
    "recovery-hint": ".ex-page-hint:not([hidden])",
    "scan-progress": ".ex-scan-progress:not([hidden])",
}
# Names deliberately identify states as well as components. New features should
# add inventory entries; otherwise they have no visual review evidence.
SCENARIOS = [
    "home", "calendar", "calendar-date", "composer-picker", "composer-picker-selected", "composer-draft", "search-idle", "search-empty", "search-failed", "search-unreadable",
    "filter", "filter-selected-scroll", "filter-long-selected", "filter-fuzzy-picker", "filter-fuzzy-selected", "page-menu", "card-filtered-tag", "card-filter-extreme", "card-filter-no-actions", "card-unreadable", "section-open", "card-expanded-narrow", "card-picker", "card-edit-compact", "card-picker-changed", "card-menu",
    "single-delete", "selection", "bulk-delete", "saved-filter",
    "card-recovery-menu-scrolled", "card-recovery-clear-scrolled", "card-mutex-feedback", "calendar-stale-warning",
    "saved-filter-error", "settings", "folder", "scan-complete",
    "scan-blocked", "scan-error", "stale", "recovery-blocked", "recovery-stale",
    "recovery-search-stale", "recovery-tag-stale", "recovery-tag-pending", "recovery-selection-stale", "scan-progress", "invalid"
]
THEMES = ("light", "dark")
WIDTHS = (320, 390, 430, 768, 1280)
manifest = {"kind": "mock-webview", "viewport_height": 900,
            "themes": list(THEMES), "widths": list(WIDTHS),
            "required": list(REQUIRED), "scenarios": list(SCENARIOS),
            "screenshots": [], "coverage": {}, "geometry": {}, "warnings": [
                "Browser mock only: mobile keyboard, platform chrome, theme plugins and "
                "native media playback require real Obsidian verification.",
                "PNG artifacts are not approved pixel goldens. Layout assertions enforce "
                "limits; human review is required before accepting intentional visual changes."
            ]}


def screenshot(page, theme, width, state, *names):
    """Capture the full screen plus unmodified runtime DOM component crops."""
    key = f"{theme}-{width}"
    assert state in SCENARIOS, state
    shot_path = OUT / f"{key}-{state}.png"
    page.screenshot(path=str(shot_path), full_page=True, animations="disabled")
    manifest["screenshots"].append(shot_path.name)
    seen = manifest["coverage"].setdefault(key, {})
    for name in names:
        assert name in REQUIRED, ("missing inventory entry", name)
        loc = page.locator(REQUIRED[name]).first
        assert loc.count() and loc.is_visible(), (key, state, name, "not visible")
        rect = loc.bounding_box()
        assert rect and rect["width"] > 0 and rect["height"] > 0, (key, state, name, rect)
        assert rect["x"] >= -1 and rect["x"] + rect["width"] <= width + 2, (
            key, state, name, "outside horizontal viewport", rect)
        path = OUT / f"{key}-{state}--{name}.png"
        loc.screenshot(path=str(path), animations="disabled")
        manifest["screenshots"].append(path.name)
        seen[name] = state


def geometry(page, theme, width):
    """Check clipping/overlap without relying on a fragile full-page pixel hash."""
    result = page.evaluate("""() => {
        const one = s => document.querySelector(s);
        const box = s => one(s)?.getBoundingClientRect();
        const composer = box('.ex-composer'), input = box('.ex-compose-text');
        const footer = box('.ex-compose-actions'), save = box('.ex-compose-actions>.ex-btn-primary');
        const card = box('.ex-card'), quote = box('.ex-card .ex-quote');
        const cardFooter = box('.ex-card .ex-card-footer');
        const tag = one('.ex-card .ex-tag');
        const cardStyles = card && getComputedStyle(one('.ex-card'));
        return {
          documentWidth: document.documentElement.scrollWidth,
          viewport: innerWidth,
          composer: composer && [composer.left, composer.right, composer.top, composer.bottom],
          input: input && [input.left, input.right, input.top, input.bottom],
          actions: footer && [footer.left, footer.right, footer.top, footer.bottom],
          save: save && [save.left, save.right, save.top, save.bottom],
          card: card && [card.left, card.right, card.top, card.bottom],
          quote: quote && [quote.left, quote.right, quote.top, quote.bottom],
          cardFooter: cardFooter && [cardFooter.left, cardFooter.right, cardFooter.top, cardFooter.bottom],
          cardPadding: cardStyles && parseFloat(cardStyles.paddingLeft),
          cardRadius: cardStyles && cardStyles.borderTopLeftRadius,
          tagRadius: tag && getComputedStyle(tag).borderTopLeftRadius,
          tagVisual: tag && getComputedStyle(tag,'::before').height,
          composerRadius: getComputedStyle(one('.ex-composer')).borderTopLeftRadius,
          textareaBorder: getComputedStyle(one('.ex-compose-text')).borderTopWidth,
          textareaBg: getComputedStyle(one('.ex-compose-text')).backgroundColor
        };
    }""")
    ctx = (theme, width, result)
    assert result["documentWidth"] <= width + 1, ("horizontal scroll", ctx)
    assert result["composer"] and result["card"], ("missing primary surface", ctx)
    assert result["input"][3] <= result["actions"][2] + 1, ("composer text/action overlap", ctx)
    assert result["actions"][3] <= result["composer"][3] + 1, ("composer footer escaped", ctx)
    assert result["save"][1] <= result["composer"][1] + 1, ("save button escaped", ctx)
    assert result["quote"][3] <= result["cardFooter"][2] + 2, ("card text/footer overlap", ctx)
    assert result["cardFooter"][3] <= result["card"][3] + 1, ("card footer escaped", ctx)
    assert result["tagRadius"] == "999px" and result["tagVisual"] == "22px", ("tag pill drift", ctx)
    assert result["composerRadius"] == "16px", ("composer shape drift", ctx)
    assert result["textareaBorder"] == "0px", ("textarea border drift", ctx)
    assert result["textareaBg"] == "rgba(0, 0, 0, 0)", ("textarea chrome drift", ctx)
    assert result["cardPadding"] == (14 if width <= 700 else 20), ("card inset drift", ctx)
    return result


def assert_native_modal_geometry(page, key, state):
    """Native Modal requires a full-screen overlay and a centered dialog shell.

    Check the host fixture independently of any plugin component styles. Otherwise
    the mock can produce left-anchored, partially shaded screenshots yet pass QA.
    """
    result = page.evaluate("""() => {
      const cover = document.querySelector('.modal-container');
      const dialog = cover?.querySelector('.modal');
      const content = dialog?.querySelector('.modal-content');
      if (!cover || !dialog || !content) return null;
      const a = cover.getBoundingClientRect(), b = dialog.getBoundingClientRect();
      return {
        cover: [a.left, a.top, a.right, a.bottom],
        dialog: [b.left, b.top, b.right, b.bottom],
        backdrop: getComputedStyle(cover).backgroundColor,
        viewport: [innerWidth, innerHeight],
      };
    }""")
    assert result is not None, (key, state, "missing native modal container")
    left, top, right, bottom = result["cover"]
    width, height = result["viewport"]
    assert abs(left) <= 1 and abs(top) <= 1 and abs(right - width) <= 1 and abs(bottom - height) <= 1, (
        key, state, "native overlay does not shade entire viewport", result)
    x, y, end_x, end_y = result["dialog"]
    assert 0 <= x <= end_x <= width and 0 <= y <= end_y <= height, (
        key, state, "modal not inside viewport", result)
    assert abs((x + end_x) / 2 - width / 2) <= 2, (
        key, state, "native dialog is not horizontally centered", result)
    assert abs((y + end_y) / 2 - height / 2) <= 2, (
        key, state, "native dialog is not vertically centered", result)
    assert result["backdrop"] != "rgba(0, 0, 0, 0)", (
        key, state, "native modal backdrop is transparent", result)
    manifest.setdefault("native_modal_geometry", {}).setdefault(key, {})[state] = result


def assert_no_runtime_errors(errors, key, state):
    assert not errors, (key, state, errors)


with sync_playwright() as playwright:
    launch = {"headless": True, "args": ["--no-sandbox"]}
    if os.environ.get("EXCERPTS_CHROMIUM"):
        launch["executable_path"] = os.environ["EXCERPTS_CHROMIUM"]
    browser = playwright.chromium.launch(**launch)
    for theme in THEMES:
        for width in WIDTHS:
            key = f"{theme}-{width}"
            page = browser.new_page(
                viewport={"width": width, "height": 900},
                device_scale_factor=1,
                has_touch=width <= 480,
                is_mobile=width <= 480,
                reduced_motion="reduce",
            )
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.set_content(html, wait_until="domcontentloaded")
            if width <= 480:
                page.evaluate("document.body.classList.add('is-mobile', 'is-phone')")
            page.wait_for_function("window.__ready === true || !!window.__error", timeout=15000)
            assert not page.evaluate("window.__error"), (key, page.evaluate("window.__error"))
            if theme == "dark":
                page.evaluate("document.documentElement.classList.add('theme-dark')")
            page.wait_for_selector(".ex-card .ex-section", timeout=15000)
            page.locator(".ex-scan-status").wait_for(state="hidden", timeout=5000)
            assert page.locator(".ex-scan-status").get_attribute("data-state") == "done"
            manifest["geometry"][key] = geometry(page, theme, width)
            assert page.locator(".ex-heatmap").count() == 0, ("calendar occupies home", key)
            screenshot(page, theme, width, "home", "page-header",
                       "composer", "composer-input", "composer-toolbar", "composer-save",
                       "composer-edit-document", "list-toolbar", "date-rail",
                       "card", "card-content", "card-sections", "card-tags",
                       "card-footer", "card-menu")
            # Exercise navigation with a nonzero feed position to catch lost anchors.
            # The preview fixture does not constrain its FileView height; model Obsidian's
            # 900px scroll viewport for this navigation state instead of testing a zero scroll.
            page.evaluate("""() => { const el = document.querySelector('.excerpts-native-host');
                el.style.height = '900px'; el.scrollTop = 120; }""")
            feed_scroll = page.locator(".excerpts-native-host").evaluate("el => el.scrollTop")
            page.locator(".ex-page-options").click()
            page.locator(".menu button", has_text="摘录日历").click()
            assert page.locator(".ex-feed-view").is_hidden(), ("feed not hidden", key)
            assert page.locator(".ex-calendar-modal").count() == 0, ("legacy modal present", key)
            assert page.locator(".ex-calendar-week").count() >= 52, ("missing calendar weeks", key)
            assert page.locator(".ex-calendar-summary").is_visible(), ("summary hidden", key)
            assert page.locator(".excerpts-native-host").evaluate("el => el.scrollTop") <= 2, (
                "calendar starts scrolled away from summary", key)
            if width <= 768:
                assert page.locator(".ex-calendar-mobile").is_visible(), ("mobile calendar missing", key)
                assert page.locator(".ex-calendar-layout").is_hidden(), ("desktop calendar visible on mobile", key)
                months = page.locator(".ex-calendar-month-heading").all_text_contents()
                assert months == sorted(months, key=lambda x: tuple(map(int, x.replace("月", "").split("年"))), reverse=True), ("months are not newest first", key, months)
                assert page.locator(".ex-calendar-month-grid").first.evaluate(
                    "el => el.scrollWidth <= el.clientWidth + 2"), ("mobile grid overflow", key)
                targets = ("calendar-panel", "calendar-grid", "calendar-back", "calendar-months")
            else:
                assert page.locator(".ex-calendar-layout").is_visible(), ("desktop calendar missing", key)
                assert page.locator(".ex-calendar-mobile").is_hidden(), ("mobile calendar visible on desktop", key)
                targets = ("calendar-panel", "calendar-grid", "calendar-back", "calendar-desktop")
            assert page.locator(".excerpts-native-host").evaluate(
                "el => el.scrollWidth <= el.clientWidth + 2"), ("page horizontal overflow", key)
            screenshot(page, theme, width, "calendar", *targets)
            page.evaluate("""() => {
              const r = window.__pane.renderer;
              r.scanStatus = 'stale'; r.renderScanStatus();
            }""")
            assert "返回摘录列表后手动刷新" in page.locator(".ex-calendar-warning").inner_text()
            assert page.locator(".ex-feed-view").is_hidden(), (key,"calendar recovery leaked feed action")
            page.evaluate("document.querySelector('.excerpts-native-host').scrollTop = 0")
            assert page.locator(".ex-calendar-warning").bounding_box()["y"] < 240, (
                key,"calendar warning outside visible top region")
            screenshot(page, theme, width, "calendar-stale-warning", "calendar-warning")
            page.evaluate("""() => {
              const r = window.__pane.renderer;
              r.scanStatus = 'done'; r.renderScanStatus();
            }""")
            active = ".ex-calendar-mobile" if width <= 768 else ".ex-calendar-layout"
            today = page.locator(active + " button.ex-calendar-day").last
            today.click()
            assert page.locator(".ex-calendar-selected").is_visible(), ("date detail not shown", key)
            assert "条摘录" in page.locator(".ex-calendar-selected").inner_text(), ("date count missing", key)
            assert today.get_attribute("aria-pressed") == "true", ("date not selected", key)
            screenshot(page, theme, width, "calendar-date", "calendar-selected")
            page.locator(".ex-calendar-back").click()
            assert page.locator(".ex-calendar-shell").is_hidden(), ("calendar not hidden", key)
            assert page.locator(".ex-feed-view").is_visible(), ("feed not restored", key)
            assert abs(page.locator(".excerpts-native-host").evaluate("el => el.scrollTop") - feed_scroll) <= 2, (
                "feed scroll was not restored", key)
            page.evaluate("""() => {const el=document.querySelector('.excerpts-native-host');
                el.style.removeProperty('height'); el.scrollTop=0;}""")

            toggle = page.locator(".ex-capture-tag-toggle")
            assert toggle.get_attribute("aria-label") == "添加标签", (key,"closed tag label")
            toggle.click()
            assert page.locator(".ex-capture-tags").is_visible()
            assert toggle.get_attribute("aria-label") == "关闭标签选择", (key,"open tag label")
            assert toggle.inner_text() == "关闭", (key,"close text")
            # Both TagPicker instances must share the same placeholder and shell.
            picker_field = page.locator(".ex-capture-tags .ex-tags-input")
            picker_geometry = picker_field.evaluate("""el => ({
              opacity: getComputedStyle(el,'::placeholder').opacity,
              radius: getComputedStyle(el.closest('.ex-tag-search')).borderTopLeftRadius,
              height: el.closest('.ex-tag-search').getBoundingClientRect().height
            })""")
            assert picker_geometry == {"opacity":"0.5","radius":"10px","height":44 if width <= 480 else 40}, (key,"capture picker",picker_geometry)
            screenshot(page, theme, width, "composer-picker",
                       "composer-tags", "composer-tag-picker")
            picker_option = page.locator(".ex-capture-tags .ex-tag-choice:not([disabled])").first
            picker_option.click()
            assert toggle.get_attribute("aria-label") == "关闭标签选择", (key,"selected tag keeps exit")
            screenshot(page, theme, width, "composer-picker-selected",
                       "composer-tags", "composer-tag-picker")
            picker_option = page.locator(".ex-capture-tags .ex-tag-choice.ex-is-active:not([disabled])").first
            # Explicitly undo the test selection so the remainder of the screenshot
            # suite continues with its original draft/tag state.
            if picker_option.count():
                picker_option.click()
            toggle.click()
            assert toggle.get_attribute("aria-label") == "添加标签", (key,"closed tag label restored")
            page.locator(".ex-compose-text").fill("一段用来检查输入换行、边距和工具栏遮挡的文字。\n第二段也保持独立。")
            assert page.locator(".ex-compose-actions > .ex-btn-primary").is_enabled()
            geometry(page, theme, width)
            screenshot(page, theme, width, "composer-draft", "composer", "composer-input")

            page.locator('.ex-toolbar button[aria-label="搜索"]').click()
            assert page.locator(".ex-search-wrap").is_visible()
            assert page.locator(".ex-search-clear").is_hidden(), (key,"empty search clear")
            screenshot(page, theme, width, "search-idle", "list-search")
            page.locator(".ex-search").fill("不存在的测试查询零结果")
            assert page.locator(".ex-search-clear").is_visible(), (key,"filled search clear")
            page.wait_for_selector(".ex-empty", timeout=15000)
            screenshot(page, theme, width, "search-empty", "list-search", "empty-results")
            assert not page.locator(".ex-page-hint").is_visible(), (key,"normal search shows intrusive recovery hint")
            # Fail a real search on the compiled plugin. No previous matching
            # cards may appear under the failed query or permit stale actions.
            page.evaluate("""() => {
              const repo = window.__plugin.repo, r = window.__pane.renderer;
              window.__originalVisualSearch = repo.search.bind(repo);
              repo.search = async () => { throw Error('visual search failure'); };
              r.searchText = '强制失败搜索';
              r.searchInput.value = r.searchText;
              r.scheduleSearch('results');
            }""")
            page.wait_for_function("window.__pane.renderer.searchFailed === true", timeout=15000)
            assert page.locator(".ex-empty-title").inner_text() == "搜索未完成", (key,"failed search looks successful")
            assert page.locator(".ex-card").count() == 0, (key,"old result remained operable")
            assert page.locator(".ex-search-clear").is_enabled(), (key,"failed search cannot be cleared")
            assert not page.locator(".ex-page-hint").is_visible(), (key,"search failure created global warning")
            screenshot(page, theme, width, "search-failed", "list-search", "empty-results")
            # One unreadable Markdown is not a valid zero-result search.
            # Exercise the real repository search rather than throwing from repo.search.
            page.evaluate("""() => {
              const repo = window.__plugin.repo, r = window.__pane.renderer;
              repo.search = window.__originalVisualSearch;
              repo.invalidate();
              window.__originalVisualRead = repo.read.bind(repo);
              repo.read = async path => path === '摘录/第二段.md'
                ? Promise.reject(Error('unreadable body'))
                : window.__originalVisualRead(path);
              r.searchText = '理解世界';
              r.searchInput.value = r.searchText;
              r.scheduleSearch('results');
            }""")
            page.wait_for_function("window.__pane.renderer.searchFailed === true", timeout=15000)
            assert page.locator(".ex-card").count() == 0, (key,"partial read showed incomplete search matches")
            assert "无法确认完整结果" in page.locator(".ex-empty-description").inner_text()
            screenshot(page, theme, width, "search-unreadable", "list-search", "empty-results")
            page.evaluate("""() => {
              const repo = window.__plugin.repo;
              repo.read = window.__originalVisualRead; repo.invalidate();
            }""")
            page.evaluate("""() => {
              const repo = window.__plugin.repo, r = window.__pane.renderer;
              repo.search = window.__originalVisualSearch;
              r.searchText = '不存在的测试查询零结果';
              r.searchInput.value = r.searchText;
              r.scheduleSearch('results');
            }""")
            page.wait_for_function("""() => {
              const r = window.__pane.renderer;
              return r.searchReady && !r.searchFailed && r.matches instanceof Set;
            }""", timeout=15000)
            page.evaluate("() => window.__pane.renderer.markStale()")
            assert page.locator(".ex-page-hint").get_attribute("data-state") == "search-stale"
            assert page.locator(".ex-recovery-action").is_visible()
            screenshot(page, theme, width, "recovery-search-stale", "recovery-action", "list-search")
            page.locator(".ex-recovery-action").click()
            assert page.locator(".ex-search").input_value() == "", (key,"recovery did not clear search")
            assert page.locator(".ex-page-hint").get_attribute("data-state") == "stale"
            page.locator(".ex-recovery-action").click()
            page.wait_for_function("window.__pane.renderer.scanStatus === 'done'", timeout=15000)
            assert page.locator(".ex-page-hint").is_hidden(), (key,"recovered search hint lingered")
            assert page.locator(".ex-search-wrap").is_visible(), (key,"search remains expanded")
            page.locator(".ex-search").press("Escape")
            page.wait_for_selector(".ex-card .ex-section", timeout=15000)

            page.locator('.ex-toolbar button[aria-label="筛选标签"]').click()
            assert page.locator(".ex-filter-tags").is_visible()
            screenshot(page, theme, width, "filter", "list-filter")
            page.locator(".ex-page-options").click()
            screenshot(page, theme, width, "page-menu", "list-menu")
            page.locator(".menu").evaluate("(el) => el.remove()")

            filter_choice = page.locator('.ex-filter-tags button', has_text="#读书笔记")
            if filter_choice.count():
                filter_choice.first.click()
            else:
                page.locator('.ex-filter-tags button', has_text="更多标签").click()
                page.locator('.menu button', has_text="#读书笔记").first.click()
            card = page.locator(".ex-card").first
            # Selecting from +N leaves this row expanded. Explicitly fold it
            # before checking the bug the user reported.
            collapse = card.locator(".ex-tag-collapse")
            if collapse.count() and collapse.is_visible():
                collapse.click()
            assert not card.locator(".ex-chips").evaluate("el => el.classList.contains('ex-tags-expanded')"), (
                key,"filtered row must be folded")
            active = card.locator(".ex-tag.ex-selected")
            assert active.is_visible(), (key,"filtered label was hidden behind +N")
            assert active.inner_text() == "#读书笔记", (key,"filtered active text")
            assert card.locator(".ex-chips .ex-tag").first.get_attribute("aria-pressed") == "true", (
                key,"active tag is not prioritized")
            more = card.locator(".ex-tag-overflow")
            if width <= 390:
                # New cards fold on the next animation frame; avoid checking
                # the initial all-visible DOM before reflow has actually run.
                page.wait_for_function("""() => {
                  const bar=document.querySelector('.ex-card .ex-chips');
                  return !!bar && !!bar.querySelector('.ex-tag-overflow:not([hidden])');
                }""", timeout=5000)
                assert more.is_visible(), (key,"narrow filtered card not folded")
            if more.is_visible():
                hidden = card.locator(".ex-tag[hidden]").count()
                assert hidden and more.inner_text() == "+" + str(hidden), (key,"filtered overflow count")
            screenshot(page, theme, width, "card-filtered-tag", "card-tags", "card-footer")
            strip = page.locator(".ex-filter-tags")
            initial_order = strip.evaluate("""el =>
              Array.from(el.querySelectorAll('button[data-tag-key]'), b => b.dataset.tagKey)""")
            strip.evaluate("el => {el.scrollLeft = el.scrollWidth}")
            scroll_x = strip.evaluate("el => el.scrollLeft")
            scroll_y = page.locator(".excerpts-native-host").evaluate("el => el.scrollTop")
            page.evaluate("window.__pane.renderer.renderTagsFilter()")
            page.wait_for_timeout(80)
            assert strip.evaluate("el => el.scrollLeft") == scroll_x, (key,"tag strip auto-scrolled")
            assert page.locator(".excerpts-native-host").evaluate("el => el.scrollTop") == scroll_y, (
                key,"tag selection moved page scroll")
            assert strip.evaluate("""el =>
              Array.from(el.querySelectorAll('button[data-tag-key]'), b => b.dataset.tagKey)""") == initial_order, (
                key,"selected filter reordered the toolbar")
            assert strip.evaluate("""el => {
              const direct=el.querySelector('button[data-tag-key="tag:读书笔记"]');
              const more=el.querySelector('button[data-tag-key="more"]');
              return direct?.getAttribute('aria-pressed')==='true' ||
                (more?.getAttribute('aria-pressed')==='true' &&
                 more?.title.includes('读书笔记'));
            }"""), (key,"selected tag not indicated at its stable position")
            screenshot(page, theme, width, "filter-selected-scroll", "list-filter")
            if width <= 390:
                page.evaluate("""() => {
                  const r=window.__pane.renderer;
                  r.tagFilter="超长筛选标签".repeat(15);r.renderTagsFilter();
                }""")
                more_selected = strip.locator('button[data-tag-key="more"]')
                assert more_selected.get_attribute("aria-pressed")=="true"
                assert more_selected.get_attribute("title").startswith("当前筛选标签：#超长筛选标签")
                assert strip.evaluate("""el =>
                  !Array.from(el.querySelectorAll('button[data-tag-key^="tag:"]'))
                    .some(b => b.textContent.includes('超长筛选标签'))"""), (
                    key,"missing long tag was promoted ahead of stable filter controls")
                assert more_selected.evaluate("""el =>
                  el.getBoundingClientRect().width <= el.parentElement.clientWidth + 1"""), (
                    key,"selected More control overflows the tag toolbar")
                screenshot(page, theme, width, "filter-long-selected", "list-filter")
                page.evaluate("""() => {const r=window.__pane.renderer;r.tagFilter="读书笔记";r.renderTagsFilter()}""")
            if width <= 390:
                lane = card.locator(".ex-chips")
                lane.evaluate("(el)=>{el.style.flex='0 0 80px';el.style.width='80px'}")
                page.evaluate("window.__pane.renderer.reflowTagRow(document.querySelector('.ex-card .ex-chips'))")
                assert not card.locator(".ex-tag.ex-selected").is_visible(), (key,"80px should safely fold active chip")
                assert card.locator(".ex-tag-overflow").is_visible(), (key,"80px must retain +N")
                assert strip.evaluate("""el => {
                  const direct=el.querySelector('button[data-tag-key="tag:读书笔记"]');
                  const more=el.querySelector('button[data-tag-key="more"]');
                  return direct?.getAttribute('aria-pressed')==='true' ||
                    (more?.getAttribute('aria-pressed')==='true' &&
                     more?.title.includes('读书笔记'));
                }"""), (key,"fallback must retain top filter selection")
                screenshot(page, theme, width, "card-filter-extreme", "card-tags", "card-footer")
                lane.evaluate("(el)=>{el.style.flex='0 0 22px';el.style.width='22px'}")
                page.evaluate("window.__pane.renderer.reflowTagRow(document.querySelector('.ex-card .ex-chips'))")
                assert card.locator(".ex-add-tag").is_hidden(), (key,"clipped add action must be hidden")
                assert card.locator(".ex-tag-overflow").is_hidden(), (key,"clipped +N must be hidden")
                assert card.locator(".ex-card-options").is_visible(), (key,"More must remain accessible")
                screenshot(page, theme, width, "card-filter-no-actions", "card-tags", "card-footer")
                lane.evaluate("(el)=>{el.style.removeProperty('flex');el.style.removeProperty('width')}")
                page.evaluate("window.__pane.renderer.reflowTagRow(document.querySelector('.ex-card .ex-chips'))")
                active = card.locator(".ex-tag.ex-selected")
            active.click()
            card = page.locator(".ex-card").first
            assert card.locator(".ex-tag").first.inner_text() == "#生活", (key,"source order restored")
            card.locator(".ex-group-trigger").first.click()
            assert card.locator(".ex-group-body:not([hidden])").count() == 1
            screenshot(page, theme, width, "section-open", "card-section-open")
            if width <= 390:
                # Expand first and then shrink: expanded rows must not bypass
                # the existing narrow fold and should restore a safe focus.
                lane = card.locator(".ex-chips")
                lane.evaluate("(el)=>{el.style.flex='0 0 130px';el.style.width='130px'}")
                page.evaluate("window.__pane.renderer.reflowTagRow(document.querySelector('.ex-card .ex-chips'))")
                overflow = card.locator(".ex-tag-overflow")
                assert overflow.is_visible(), (key,"no overflow for expanded-shrink test")
                overflow.click()
                assert lane.evaluate("el=>el.classList.contains('ex-tags-expanded')")
                card.locator(".ex-tag-collapse").focus()
                lane.evaluate("(el)=>{el.style.flex='0 0 22px';el.style.width='22px'}")
                page.evaluate("window.__pane.renderer.reflowTagRow(document.querySelector('.ex-card .ex-chips'))")
                assert not lane.evaluate("el=>el.classList.contains('ex-tags-expanded')"), (
                    key,"unsafe expanded lane did not auto-fold")
                assert card.locator(".ex-card-options").is_visible(), (key,"card More inaccessible")
                assert card.locator(".ex-card-options").evaluate("el=>document.activeElement===el"), (
                    key,"collapsed focus not restored to an available control")
                screenshot(page, theme, width, "card-expanded-narrow", "card-tags", "card-footer")
                lane.evaluate("(el)=>{el.style.removeProperty('flex');el.style.removeProperty('width')}")
                page.evaluate("window.__pane.renderer.reflowTagRow(document.querySelector('.ex-card .ex-chips'))")
            card.locator(".ex-add-tag").click()
            assert card.locator(".ex-tag-editor").is_visible()
            tag_box = card.locator(".ex-tag-editor").bounding_box()
            footer_box = card.locator(".ex-card-footer").bounding_box()
            assert tag_box["y"] >= footer_box["y"] + footer_box["height"] - 1, (
                key, "card picker must follow footer")
            assert card.locator(".ex-add-tag").get_attribute("aria-label") == "取消标签编辑", (key,"cancel entry")
            assert card.locator(".ex-tag-selected").is_visible(), (key,"selected preview")
            assert card.locator(".ex-tag-selected-chip").count() >= 1, (key,"preview content")
            assert card.locator(".ex-chips .ex-tag").count() == 0, (key,"old tags remain visible")
            assert page.locator(".ex-page-hint").is_hidden(), (key,"normal tag edit shows intrusive recovery hint")
            screenshot(page, theme, width, "card-picker",
                       "card-tag-editor", "card-tag-search",
                       "card-tag-options", "card-tag-actions")
            if width <= 390:
                footer = card.locator(".ex-card-footer")
                initial_preview = card.locator(".ex-tag-editor-count").inner_text()
                footer.evaluate("(el)=>{el.style.width='90px'}")
                page.evaluate("window.__pane.renderer.reflowTagRow(document.querySelector('.ex-card .ex-chips'))")
                assert footer.evaluate("el=>el.classList.contains('ex-edit-compact')"), (
                    key,"editing footer not safely compacted")
                assert card.locator(".ex-card-actions").is_hidden(), (key,"disabled More remains visible")
                cancel = card.locator(".ex-add-tag")
                assert cancel.bounding_box()["width"] >= 44, (key,"cancel hit target too narrow")
                assert cancel.is_visible() and card.locator(".ex-tag-done").is_visible(), (
                    key,"edit exit or completion unavailable")
                assert card.locator(".ex-tag-editor-count").inner_text() == initial_preview, (
                    key,"resize unexpectedly changed draft")
                screenshot(page, theme, width, "card-edit-compact", "card-footer", "card-tag-editor")
                footer.evaluate("(el)=>{el.style.removeProperty('width')}")
                page.evaluate("window.__pane.renderer.reflowTagRow(document.querySelector('.ex-card .ex-chips'))")
                assert not footer.evaluate("el=>el.classList.contains('ex-edit-compact')"), (
                    key,"editing layout failed to restore")
            choice = card.locator(".ex-tag-choice:not([disabled])").first
            choice.click()
            assert "未保存" in card.locator(".ex-tag-editor-count").inner_text(), (key,"staged edit cue")
            screenshot(page, theme, width, "card-picker-changed",
                       "card-tag-editor", "card-tag-search", "card-tag-options")
            page.evaluate("() => window.__pane.renderer.markStale()")
            assert card.locator(".ex-tag-done").is_disabled(), (key,"stale tag edit permits unsafe save")
            assert card.locator(".ex-tag-cancel").is_enabled(), (key,"stale tag cancel locked")
            assert card.locator(".ex-tag-edit-warning").is_visible()
            assert page.locator(".ex-page-hint").is_hidden(), (key,"duplicated stale tag warning")
            assert "取消标签编辑后刷新" in card.locator(".ex-tag-edit-warning").inner_text()
            screenshot(page, theme, width, "recovery-tag-stale", "card-tag-editor", "card-tag-actions")
            card.locator(".ex-tag-cancel").click()
            assert card.locator(".ex-tag-editor").is_hidden(), (key,"cancel closes editor")
            assert page.locator(".ex-page-hint").get_attribute("data-state") == "stale"
            page.locator(".ex-recovery-action").click()
            page.wait_for_function("window.__pane.renderer.scanStatus === 'done'", timeout=15000)
            # A pending native tag write cannot be cancelled: the warning must not
            # instruct the user to press a disabled Cancel button.
            card.locator(".ex-add-tag").click()
            card.locator(".ex-tag-choice:not([disabled])").first.click()
            page.evaluate("""() => {
              const r = window.__pane.renderer;
              const native = r.repo.setFrontmatterTags.bind(r.repo);
              r.repo.setFrontmatterTags = async (...args) => {
                await new Promise((resolve,reject) => { window.__tagWriteReject = reject; });
                return native(...args);
              };
              window.__restoreTagWrite = () => { r.repo.setFrontmatterTags = native; };
            }""")
            card.locator(".ex-tag-done").click()
            page.wait_for_function("window.__pane.renderer.pendingTags.size > 0 && !!window.__tagWriteReject")
            page.evaluate("() => window.__pane.renderer.markStale()")
            assert "保存中" in card.locator(".ex-tag-editor-count").inner_text()
            assert card.locator(".ex-tag-done").is_disabled()
            assert card.locator(".ex-tag-cancel").is_disabled()
            assert card.locator(".ex-tag-edit-warning").is_hidden(), (key,"unavailable cancel instruction")
            screenshot(page, theme, width, "recovery-tag-pending", "card-tag-editor", "card-tag-actions")
            page.evaluate("""() => {
              window.__tagWriteReject(new Error('forced visual-fixture failure'));
              window.__restoreTagWrite();
            }""")
            page.wait_for_function("window.__pane.renderer.pendingTags.size === 0")
            assert card.locator(".ex-tag-edit-warning").is_visible(), (key,"stale recovery missing after write failure")
            assert card.locator(".ex-tag-cancel").is_enabled()
            card.locator(".ex-tag-cancel").click()
            assert page.locator(".ex-page-hint").get_attribute("data-state") == "stale"
            page.locator(".ex-recovery-action").click()
            page.wait_for_function("window.__pane.renderer.scanStatus === 'done'", timeout=15000)
            card.locator(".ex-card-options").click()
            page.wait_for_selector(".menu button", timeout=8000)
            screenshot(page, theme, width, "card-menu", "list-menu")
            page.locator(".menu button", has_text="删除摘录").click()
            assert page.locator(".ex-delete-modal").is_visible()
            assert_native_modal_geometry(page, key, "single-delete")
            screenshot(page, theme, width, "single-delete", "delete-single-dialog")
            page.locator(".ex-delete-cancel").click()

            page.evaluate("() => { document.querySelector('.excerpts-native-host').scrollTop = 0; }")
            page.locator(".ex-page-options").click()
            page.locator(".menu button", has_text="批量选择").click()
            assert page.locator(".ex-selection-toolbar").is_visible()
            selection_geometry = page.evaluate("""() => {
              const host = document.querySelector('.excerpts-native-host');
              const root = host.querySelector(':scope > .excerpts-root');
              const toolbar = host.querySelector(':scope > .ex-selection-toolbar');
              const header = root.querySelector('.ex-header');
              const box = toolbar.getBoundingClientRect();
              const viewport = host.getBoundingClientRect();
              const inner = toolbar.querySelector('.ex-selection-inner');
              const innerBox = inner.getBoundingClientRect();
              const style = getComputedStyle(inner);
              const buttons = [...inner.querySelectorAll('button')];
              return {
                directChild: toolbar.parentElement === host,
                firstChild: host.firstElementChild === toolbar,
                nextRoot: toolbar.nextElementSibling === root,
                nested: root.querySelector('.ex-selection-toolbar') !== null,
                gap: box.top - viewport.top,
                innerTopGap: innerBox.top - box.top,
                innerLeftGap: innerBox.left - box.left,
                innerRightGap: box.right - innerBox.right,
                rootPaddingTop: getComputedStyle(root).paddingTop,
                toolbarPosition: getComputedStyle(toolbar).position,
                toolbarPaddingBottom: getComputedStyle(toolbar).paddingBottom,
                toolbarBackground: getComputedStyle(toolbar).backgroundColor,
                innerBackground: style.backgroundColor,
                innerRadius: style.borderTopLeftRadius,
                innerBorder: style.borderTopWidth,
                innerShadow: style.boxShadow,
                buttons: buttons.map(button => {
                  const r = button.getBoundingClientRect();
                  const css = getComputedStyle(button);
                  const hit = document.elementFromPoint(r.left + r.width/2,r.top + r.height/2);
                  return {text: button.textContent, height:r.height, width:r.width,
                    background:css.backgroundColor, radius:css.borderTopLeftRadius,
                    boxShadow:css.boxShadow, hit:button.contains(hit)};
                }),
                headerDisplay: getComputedStyle(header).display,
                horizontalOverflow: document.documentElement.scrollWidth > innerWidth + 1
              };
            }""")
            assert selection_geometry["directChild"] and selection_geometry["firstChild"] and selection_geometry["nextRoot"], (
                key, "selection toolbar not a direct first child of native host", selection_geometry)
            assert not selection_geometry["nested"], (key,"nested selection toolbar remains",selection_geometry)
            assert abs(selection_geometry["gap"]) <= 1, (key,"selection starts in normal document flow",selection_geometry)
            assert selection_geometry["rootPaddingTop"] == "0px", (key,"selection feed top padding",selection_geometry)
            assert selection_geometry["toolbarPosition"] == "static", (key,"selection remains sticky",selection_geometry)
            assert abs(selection_geometry["innerTopGap"] - 12) <= 1, (key,"selection top breathing room",selection_geometry)
            assert selection_geometry["innerLeftGap"] >= 11 and selection_geometry["innerRightGap"] >= 11, (
                key,"selection alignment",selection_geometry)
            assert selection_geometry["toolbarPaddingBottom"] == "8px", (key,"selection/list gap",selection_geometry)
            assert selection_geometry["toolbarBackground"] in ("transparent","rgba(0, 0, 0, 0)"), (
                key,"selection toolbar adds a background layer",selection_geometry)
            assert selection_geometry["innerBackground"] in ("transparent","rgba(0, 0, 0, 0)"), (
                key,"selection inner adds a grey panel",selection_geometry)
            assert selection_geometry["innerRadius"] == "0px" and selection_geometry["innerBorder"] == "0px", (
                key,"selection still has card edge",selection_geometry)
            assert selection_geometry["innerShadow"] == "none", (key,"selection still casts shadow",selection_geometry)
            assert len(selection_geometry["buttons"]) == 3 and all(
                btn["height"] >= 44 and btn["width"] >= 44 and btn["hit"] and
                btn["background"] in ("transparent","rgba(0, 0, 0, 0)") and
                btn["boxShadow"] == "none" and btn["radius"] == "0px"
                for btn in selection_geometry["buttons"]
            ), (key,"selection buttons remain oversized pills",selection_geometry)
            assert selection_geometry["headerDisplay"] == "none", (key,"own header still visible",selection_geometry)
            assert not selection_geometry["horizontalOverflow"], (key,"selection horizontal overflow",selection_geometry)
            manifest.setdefault("selection_geometry", {})[key] = selection_geometry
            assert page.locator(".ex-selection-toolbar button").count() == 3
            assert page.locator(".ex-selection-footer").count() == 0
            assert page.locator(".ex-selection-toolbar .ex-delete-selected").count() == 1
            page.locator(".ex-card").first.click(position={"x": 10, "y": 10})
            assert page.locator(".ex-card[aria-checked='true']").count() >= 1
            assert page.locator(".ex-page-hint").is_hidden(), (key,"normal selection shows intrusive recovery hint")
            screenshot(page, theme, width, "selection",
                       "selection-toolbar", "selection-card")
            page.locator(".ex-delete-selected").click()
            assert page.locator(".ex-delete-modal").is_visible()
            assert_native_modal_geometry(page, key, "bulk-delete")
            screenshot(page, theme, width, "bulk-delete", "delete-bulk-dialog")
            page.locator(".ex-delete-cancel").click()
            page.evaluate("() => window.__pane.renderer.markStale()")
            assert "完成后刷新" in page.locator(".ex-selection-count").inner_text()
            assert page.locator(".ex-delete-selected").is_disabled()
            assert page.locator(".ex-page-hint").is_hidden(), (key,"selection duplicates local recovery")
            assert "列表已变化" in page.locator(".ex-selection-count").inner_text()
            assert page.locator(".ex-select-done").is_enabled(), (key,"selection exit locked")
            screenshot(page, theme, width, "recovery-selection-stale",
                       "selection-toolbar")
            page.locator(".ex-select-done").click()
            assert page.locator(".ex-page-hint").get_attribute("data-state") == "stale"
            page.locator(".ex-recovery-action").click()
            page.wait_for_function("window.__pane.renderer.scanStatus === 'done'", timeout=15000)

            # Saving a filter is a separate native dialog, not part of the card.
            page.locator(".ex-filter-tags button").nth(1).click()
            page.locator(".ex-page-options").click()
            page.locator(".menu button", has_text="保存当前筛选").click()
            assert page.locator(".ex-save-page-modal").is_visible()
            assert_native_modal_geometry(page, key, "saved-filter")
            screenshot(page, theme, width, "saved-filter", "saved-filter-dialog")
            page.locator(".ex-save-page-input").fill("")
            modal_field = page.locator(".ex-save-page-input")
            assert modal_field.evaluate("""el => ({
              opacity: getComputedStyle(el,'::placeholder').opacity,
              radius: getComputedStyle(el).borderTopLeftRadius,
              outline: getComputedStyle(el).outlineWidth
            })""") == {"opacity":"0.5","radius":"10px","outline":"2px"}, (key,"modal field")
            assert page.locator(".ex-save-page-submit").is_disabled()
            screenshot(page, theme, width, "saved-filter-error", "saved-filter-error")
            page.locator(".ex-save-page-cancel").click()

            # Settings uses the native Setting API mock; never rendered from
            # recreated plugin markup, so field names/choices track actual source.
            page.evaluate("""() => {
              const tab = window.__plugin.settingTab;
              if (!tab) throw Error('setting tab was not registered');
              tab.display();
              document.body.append(tab.containerEl);
              document.getElementById('mount').hidden = true;
            }""")
            assert page.locator(".ex-settings-fixture .setting-item").count() >= 4, (key, "settings")
            path_field = page.locator(".ex-settings-root .setting-item-control input[type='text']").first
            assert path_field.is_visible(), (key,"path input missing")
            path_geometry = path_field.evaluate("""el => ({
              opacity: getComputedStyle(el,'::placeholder').opacity,
              height: el.getBoundingClientRect().height,
              width: el.getBoundingClientRect().width,
              right: el.getBoundingClientRect().right
            })""")
            assert path_geometry["opacity"] == "0.5" and path_geometry["width"] > 0, (key,"path field",path_geometry)
            assert path_geometry["right"] <= width + 1, (key,"path input overflow",path_geometry)
            if width <= 480:
                assert path_geometry["height"] >= 44, (key,"path touch target",path_geometry)
            controls = path_field.locator("xpath=..")
            create_button = controls.locator("button")
            assert create_button.count() == 1, (key,"create control")
            field_box = path_field.bounding_box()
            button_box = create_button.bounding_box()
            if width <= 480:
                info_box = page.locator(".ex-settings-root .setting-item").first.locator(
                    ".setting-item-info").bounding_box()
                assert path_geometry["width"] >= 120, (
                    key, "mobile path input is too narrow", path_geometry)
                assert 80 <= button_box["width"] <= 120 and button_box["height"] >= 44, (
                    key, "mobile create button geometry", button_box)
                assert info_box and info_box["width"] >= width - 64, (
                    key, "mobile setting description was squeezed", info_box)
                assert create_button.inner_text() == "创建并打开", (
                    key, "mobile create action label changed")
            assert abs((field_box["y"] + field_box["height"]/2) -
                       (button_box["y"] + button_box["height"]/2)) <= 4, (
                       key,"settings path and create button must remain inline",field_box,button_box)
            assert 4 <= button_box["x"] - (field_box["x"] + field_box["width"]) <= 12, (
                key, "settings path and create button gap", field_box, button_box)
            assert button_box["x"] + button_box["width"] <= width + 1, (
                   key,"create button overflow",button_box)
            screenshot(page, theme, width, "settings", "settings")
            page.evaluate("""() => {
              document.querySelector('.ex-settings-fixture').remove();
              document.getElementById('mount').hidden = false;
            }""")

            # A folder opened from the file explorer uses a distinct ItemView,
            # but the same compiled card renderer and visual contract.
            page.evaluate("""async () => {
              const plugin = window.__plugin;
              if (!plugin.folderFactory) throw Error('folder view was not registered');
              const pane = plugin.folderFactory({});
              pane.contentEl.classList.add('ex-folder-fixture');
              document.body.append(pane.contentEl);
              await pane.setState({folderPath:'摘录'}, {});
              window.__folderView = pane;
              document.getElementById('mount').hidden = true;
            }""")
            page.wait_for_selector(".ex-folder-fixture .ex-card .ex-section", timeout=15000)
            screenshot(page, theme, width, "folder", "folder-view")
            page.evaluate("""async () => {
              await window.__folderView.onClose();
              window.__folderView.contentEl.remove();
              document.getElementById('mount').hidden = false;
            }""")

            # A long real index must offer recovery at the current scroll position.
            # Keep the same compiled bundle and virtualized list; do not fabricate cards.
            page.evaluate("""() => {
              for (let i = 0; i < 25; i++) {
                add('摘录/滚动验收-' + i + '.md',
                  '用于测试长列表中部的恢复入口和滚动位置。第 ' + i + ' 条。', ['生活'], i + 5);
              }
              const r = window.__pane.renderer;
              r.searchText = ''; r.searchInput.value = '';
              r.tagFilter = ''; r.matches = null;
              window.__plugin.refreshViews(true);
            }""")
            page.wait_for_function("window.__pane.renderer.scanStatus === 'done' && window.__pane.renderer.items.length >= 28", timeout=15000)
            page.evaluate("""() => {
              const host = document.querySelector('.excerpts-native-host');
              host.style.height = '900px';
              host.scrollTop = 520;
            }""")
            assert page.locator(".excerpts-native-host").evaluate("el => el.scrollTop") >= 300, (
                key,"long list did not scroll")
            # The long real virtualized list must hold the visible card's screen
            # position when the header/composer disappear and return.
            page.evaluate("""() => {
              const host = document.querySelector('.excerpts-native-host');
              host.scrollTop = Math.min(1700, host.scrollHeight - host.clientHeight - 300);
            }""")
            page.wait_for_function("""() => {
              const host = document.querySelector('.excerpts-native-host');
              const r = host.getBoundingClientRect();
              return host.scrollTop > 600 && [...document.querySelectorAll('.ex-card')].some(card => {
                const box = card.getBoundingClientRect();
                return box.top > r.top + 120 && box.bottom < r.bottom - 20;
              });
            }""", timeout=15000)
            deep_entry = page.evaluate("""() => {
              const host = document.querySelector('.excerpts-native-host');
              const r = host.getBoundingClientRect();
              const card = [...document.querySelectorAll('.ex-card')].find(card => {
                const box = card.getBoundingClientRect();
                return box.top > r.top + 120 && box.bottom < r.bottom - 20;
              });
              if (!card) throw Error('no fully visible card before selection');
              const path = card.dataset.path;
              const before = card.getBoundingClientRect().top;
              window.__deepSelectionCardPath = path;
              window.__pane.renderer.enterSelectionMode();
              const after = document.querySelector('.ex-card[data-path="' + CSS.escape(path) + '"]')?.getBoundingClientRect().top;
              return {before, after, scrollTop:host.scrollTop};
            }""")
            assert deep_entry["after"] is not None and abs(deep_entry["after"] - deep_entry["before"]) <= 3, (
                key,"entering selection shifts the visible card",deep_entry)
            assert page.locator(".ex-selection-toolbar").is_visible()
            flowing = page.evaluate("""() => {
              const host = document.querySelector('.excerpts-native-host');
              const bar = host.querySelector(':scope > .ex-selection-toolbar');
              const viewport = host.getBoundingClientRect();
              const initial = bar.getBoundingClientRect();
              const startScroll = host.scrollTop;
              host.scrollTop += 120;
              const shifted = bar.getBoundingClientRect();
              const movedScroll = host.scrollTop - startScroll;
              host.scrollTop = startScroll;
              return {
                position: getComputedStyle(bar).position,
                initiallyOffscreen: initial.bottom <= viewport.top + 1,
                movedScroll, movedPixels: shifted.top - initial.top,
                restoredScroll: host.scrollTop
              };
            }""")
            assert flowing["position"] == "static" and flowing["initiallyOffscreen"], (
                key,"selection controls should scroll naturally out of view",flowing)
            assert flowing["movedScroll"] > 0 and abs(flowing["movedPixels"] + flowing["movedScroll"]) <= 2, (
                key,"selection toolbar is still sticky or detached from scroll",flowing)
            manifest.setdefault("selection_flow", {})[key] = flowing
            deep_exit = page.evaluate("""() => {
              const host = document.querySelector('.excerpts-native-host');
              const card = document.querySelector('.ex-card[data-path="' + CSS.escape(window.__deepSelectionCardPath) + '"]');
              const before = card?.getBoundingClientRect().top;
              document.querySelector('.ex-select-done').click();
              const after = document.querySelector('.ex-card[data-path="' + CSS.escape(window.__deepSelectionCardPath) + '"]')?.getBoundingClientRect().top;
              return {before, after, scrollTop:host.scrollTop,
                      headerDisplay:getComputedStyle(document.querySelector('.ex-header')).display};
            }""")
            assert deep_exit["before"] is not None and deep_exit["after"] is not None, (
                key,"visible card lost on leaving selection",deep_exit)
            assert abs(deep_exit["after"] - deep_exit["before"]) <= 4, (
                key,"leaving selection shifts the visible card",deep_exit)
            assert deep_exit["headerDisplay"] != "none", (key,"normal header not restored",deep_exit)
            manifest.setdefault("selection_deep_scroll", {})[key] = {
              "enter": deep_entry, "exit": deep_exit
            }
            page.evaluate("""() => {
              const host = document.querySelector('.excerpts-native-host');
              host.scrollTop = 520;
            }""")
            page.evaluate("() => window.__pane.renderer.markStale()")
            # Query and click one currently mounted card in a single browser
            # turn; the virtualizer is free to recycle its other row nodes.
            assert page.evaluate("""() => {
              const button = [...document.querySelectorAll('.ex-card-options')].find(el => {
                const rect = el.getBoundingClientRect();
                return el.isConnected && rect.width > 0 && rect.y >= 0 && rect.y <= 830;
              });
              if (!button || button.disabled) return false;
              button.click();
              return true;
            }"""), (key,"no usable card menu at the current scroll position")
            page.wait_for_selector(".menu button", timeout=8000)
            assert page.locator(".excerpts-native-host").evaluate("el => el.scrollTop") >= 200, (
                key,"opening a card menu reset scroll")
            assert page.locator(".menu button", has_text="刷新摘录").count() == 1, (
                key,"manual refresh not offered inside scrolled card menu")
            screenshot(page, theme, width, "card-recovery-menu-scrolled", "list-menu")
            page.locator(".menu button", has_text="刷新摘录").click()
            page.wait_for_function("window.__pane.renderer.scanStatus === 'done'", timeout=15000)
            page.wait_for_function("""() => {
              const cards = [...document.querySelectorAll('.ex-card')].filter(card => {
                const rect = card.getBoundingClientRect();
                return rect.width > 0 && rect.y < innerHeight && rect.bottom > 0;
              });
              return cards.length > 0 && cards.every(card => !card.classList.contains('ex-card-loading'));
            }""", timeout=15000)
            page.evaluate("""() => {
              const owner = {};
              window.__lockReviewOwner = owner;
              if (!window.__plugin.tryAcquireScan(owner)) throw Error('mutex unavailable');
              window.__pane.renderer.syncControls();
            }""")
            # Record mounted paths, then move the *real* virtualized scroll
            # container under the lock. The new row must inherit all restrictions.
            page.evaluate("""() => {
              const host = document.querySelector('.excerpts-native-host');
              window.__lockedOriginalRows = new Set([...document.querySelectorAll('.ex-card')]
                .map(card => card.dataset.path));
              host.scrollTop = Math.min(host.scrollHeight - host.clientHeight, host.scrollTop + 1450);
            }""")
            page.wait_for_function("""() => [...document.querySelectorAll('.ex-card')].some(card =>
              !window.__lockedOriginalRows.has(card.dataset.path) &&
              card.getBoundingClientRect().top < innerHeight &&
              card.getBoundingClientRect().bottom > 0)""", timeout=15000)
            assert page.evaluate("""() => {
              const fresh = [...document.querySelectorAll('.ex-card')].find(card => {
                const rect = card.getBoundingClientRect();
                return !window.__lockedOriginalRows.has(card.dataset.path) &&
                  rect.top >= 0 && rect.top < innerHeight - 60;
              });
              if (!fresh) return false;
              window.__newLockedCard = fresh;
              const more = fresh.querySelector('.ex-card-options');
              const add = fresh.querySelector('.ex-add-tag');
              const tags = [...fresh.querySelectorAll('.ex-tag')];
              return !!more && !more.disabled &&
                more.dataset.exReasonOnly === 'true' &&
                more.getAttribute('aria-label').includes('查看操作受限原因') &&
                !more.hasAttribute('aria-haspopup') &&
                !!add && add.disabled &&
                tags.length > 0 && tags.every(tag => tag.disabled);
            }"""), (key, "new virtual card failed to inherit mutex controls")
            # Inspect the currently mounted DOM within one JS evaluation:
            # virtual rows may recycle between separate Playwright locators.
            assert page.evaluate("""() => {
              const buttons = [...document.querySelectorAll('.ex-card-options')];
              const candidate = buttons.find(button => {
                const rect = button.getBoundingClientRect();
                return button.isConnected && rect.width > 0 && rect.y >= 0 && rect.y <= 830;
              });
              if (!candidate) return false;
              window.__reviewMenuButton = candidate;
              return !candidate.disabled &&
                candidate.dataset.exReasonOnly === 'true' &&
                !candidate.hasAttribute('aria-disabled') &&
                !candidate.hasAttribute('aria-haspopup') &&
                candidate.getAttribute('aria-label').includes('查看操作受限原因');
            }"""), (key,"locked card must expose reason without file operations")
            screenshot(page, theme, width, "card-mutex-feedback")
            page.evaluate("""() => {
              window.__notices = [];
              window.__reviewMenuButton.click();
            }""")
            assert any("另一个摘录页面正在操作" in x for x in page.evaluate("window.__notices || []")), (
                key,"blocked card did not explain the mutex")
            assert page.locator(".menu").count() == 0, (key,"blocked card exposed unsafe file actions")
            page.evaluate("""() => {
              window.__plugin.releaseScan(window.__lockReviewOwner);
              const fresh = window.__newLockedCard;
              if (!fresh?.isConnected || fresh.querySelector('.ex-add-tag')?.disabled ||
                  [...fresh.querySelectorAll('.ex-tag')].some(tag => tag.disabled))
                throw Error('newly mounted card did not unlock after mutex release');
              const r = window.__pane.renderer;
              // Trigger a real committed search while keeping the large index.
              r.searchText = '滚动验收';
              r.searchInput.value = r.searchText;
              r.scheduleSearch('results');
            }""")
            page.wait_for_function("""() => {
              const r = window.__pane.renderer;
              return r.searchReady && r.matches && r.matches.size >= 25;
            }""", timeout=15000)
            page.evaluate("""() => {
              const host = document.querySelector('.excerpts-native-host');
              host.scrollTop = 460;
              window.__pane.renderer.markStale();
            }""")
            before_clear = page.evaluate("""() => {
              const host = document.querySelector('.excerpts-native-host');
              const viewport = host.getBoundingClientRect();
              const card = [...document.querySelectorAll('.ex-card')].find(el => {
                const rect = el.getBoundingClientRect();
                return rect.width > 0 && rect.bottom > viewport.top + 25 &&
                  rect.top < viewport.bottom - 25;
              });
              if (!card) return null;
              const rect = card.getBoundingClientRect();
              return {path: card.dataset.path, y: rect.top - viewport.top,
                scrollTop: host.scrollTop};
            }""")
            assert before_clear and before_clear["scrollTop"] >= 300, (
                key,"cannot review a mid-list search recovery",before_clear)
            page.evaluate("() => window.__pane.renderer.clearSearchForRecovery()")
            after_clear = page.evaluate("""path => {
              const host = document.querySelector('.excerpts-native-host');
              const card = [...document.querySelectorAll('.ex-card')].find(el =>
                el.dataset.path === path && el.isConnected);
              return card ? {path:card.dataset.path,
                y:card.getBoundingClientRect().top - host.getBoundingClientRect().top,
                scrollTop:host.scrollTop} : null;
            }""", before_clear["path"])
            assert after_clear and abs(after_clear["y"] - before_clear["y"]) <= 3, (
                key,"clearing search lost the visible excerpt anchor",before_clear,after_clear)
            assert page.locator(".ex-page-hint").get_attribute("data-state") == "stale"
            screenshot(page, theme, width, "card-recovery-clear-scrolled", "recovery-hint")
            page.locator(".ex-recovery-action").click()
            page.wait_for_function("window.__pane.renderer.scanStatus === 'done'", timeout=15000)
            page.evaluate("""() => {
              document.querySelector('.excerpts-native-host').style.removeProperty('height');
            }""")

            # The completed index is real; exercise its visual feedback separately.
            page.evaluate("""() => {
              const renderer = window.__pane.renderer;
              if (renderer.scanStatus !== 'done') throw Error('expected ready index');
              renderer.completionVisible = true;
              renderer.renderScanStatus();
            }""")
            assert page.locator(".ex-scan-status").is_visible()
            screenshot(page, theme, width, "scan-complete", "scan-status")
            page.evaluate("""() => {
              const renderer = window.__pane.renderer;
              renderer.completionVisible = false;
              renderer.renderScanStatus();
            }""")
            assert not page.locator(".ex-scan-status").is_visible()
            # The native Obsidian fuzzy selector remains bounded independently of
            # an arbitrarily large number of indexed tags.
            page.evaluate("""() => {
              const r=window.__pane.renderer;
              r.availableTags=[...r.availableTags,...Array.from({length:70},(_,i)=>
                '查找标签'+String(i).padStart(3,'0'))];
              r.filterOpen=true; r.renderTagsFilter();
            }""")
            page.locator(".ex-filter-tags button", has_text="更多标签").click()
            assert page.locator(".menu button").count() == 41, (key,"tag menu overflowed")
            assert page.locator(".menu button").first.inner_text() == "查找全部标签…", (
                key,"native lookup must be immediately reachable in the capped menu")
            page.locator(".menu button").first.click()
            assert page.locator(".native-fuzzy").is_visible(), (key,"native fuzzy modal absent")
            page.locator(".native-fuzzy input").fill("查找标签069")
            assert page.locator(".native-fuzzy-results button").count() == 1
            screenshot(page, theme, width, "filter-fuzzy-picker", "native-tag-picker")
            page.locator(".native-fuzzy-results button").first.click()
            assert page.locator(".native-fuzzy").count() == 0, (key,"tag modal failed to close")
            selected_more = page.locator('.ex-filter-tags button[data-tag-key="more"]')
            assert selected_more.get_attribute("aria-pressed") == "true", (
                key,"fuzzy-selected distant tag must retain selection in More")
            assert "查找标签069" in selected_more.get_attribute("title"), (
                key,"fuzzy-selected tag identity missing from More")
            assert not page.locator('.ex-filter-tags button[data-tag-key="tag:查找标签069"]').count(), (
                key,"fuzzy selection must not promote a distant chip")
            screenshot(page, theme, width, "filter-fuzzy-selected", "list-filter")
            page.evaluate("""() => {
              const r=window.__pane.renderer;
              r.tagFilter='';r.filterOpen=false;r.rebuildAvailableTags();
              r.renderTagsFilter();r.drawCards('results');
            }""")
            # Card read failures must stay inside the affected card, not broadcast
            # an independent Notice for every background read.
            page.evaluate("""async () => {
              const r=window.__pane.renderer,repo=window.__plugin.repo;
              const card=document.querySelector('.ex-card');
              window.__initialNoticeCount=(window.__notices||[]).length;
              window.__readBeforeFailure=repo.read.bind(repo);
              repo.read=async path => path === card.dataset.path
                ? Promise.reject(Error('unreadable fixture card'))
                : window.__readBeforeFailure(path);
              await r.hydrate(r.items.find(x=>x.path===card.dataset.path),card,r.renderToken);
            }""")
            assert page.locator(".ex-card .ex-preview-error").count() == 1, (
                key,"targeted read failure changed unrelated cards")
            assert "摘录加载失败" in page.locator(".ex-card .ex-preview-error").first.inner_text()
            assert page.locator(".ex-card:has(.ex-preview-error).ex-card-loading").count() == 0, (
                key,"the failed card retained its own loading skeleton")
            assert page.evaluate("(window.__notices||[]).length===window.__initialNoticeCount"), (
                key,"background card failure flooded Notice")
            screenshot(page, theme, width, "card-unreadable", "card-content")
            page.evaluate("""async () => {
              const r=window.__pane.renderer,repo=window.__plugin.repo;
              repo.read=window.__readBeforeFailure;
              const card=document.querySelector('.ex-card');
              await r.hydrate(r.items.find(x=>x.path===card.dataset.path),card,r.renderToken);
            }""")
            # Persistent exceptional statuses share the existing painter.
            page.evaluate("""() => {
              const renderer = window.__pane.renderer;
              renderer.scanStatus = 'blocked';
              renderer.renderScanStatus();
            }""")
            assert page.locator(".ex-scan-status").is_visible()
            screenshot(page, theme, width, "scan-blocked", "scan-status")
            assert page.locator(".ex-recovery-action").is_visible()
            screenshot(page, theme, width, "recovery-blocked", "recovery-action")
            page.evaluate("""() => {
              const renderer = window.__pane.renderer;
              renderer.scanStatus = 'error';
              renderer.renderScanStatus();
            }""")
            assert page.locator(".ex-scan-status").is_visible()
            screenshot(page, theme, width, "scan-error", "scan-status")
            page.evaluate("""() => {
              const renderer = window.__pane.renderer;
              renderer.scanStatus = 'stale';
              renderer.lastScanCount = 3;
              renderer.renderScanStatus();
            }""")
            assert page.locator(".ex-scan-status").get_attribute("data-state") == "stale"
            screenshot(page, theme, width, "stale", "scan-status")
            assert page.locator(".ex-page-hint").is_visible()
            screenshot(page, theme, width, "recovery-stale", "recovery-action")
            page.evaluate("""() => {
              const r = window.__pane.renderer;
              r.scanStatus = 'scanning';
              r.scanDone = 2; r.scanTotal = 3; r.renderScanStatus();
            }""")
            assert page.locator(".ex-scan-progress").is_visible()
            screenshot(page, theme, width, "scan-progress", "scan-progress")
            page.evaluate("() => window.__pane.renderer.invalidateHome('path')")
            assert page.locator(".ex-page-hint").is_visible()
            screenshot(page, theme, width, "invalid", "invalid-page")
            assert_no_runtime_errors(errors, key, "all states")
            page.close()
            print("visual-qa OK", key, "states:", len(SCENARIOS))

    browser.close()

for theme in THEMES:
    for width in WIDTHS:
        key = f"{theme}-{width}"
        visible_layout = "calendar-months" if width <= 768 else "calendar-desktop"
        missing = set(REQUIRED).difference(manifest["coverage"].get(key, {}))
        missing.difference_update({"calendar-months", "calendar-desktop"} - {visible_layout})
        assert not missing, ("visual inventory is incomplete", key, sorted(missing))
manifest["screenshots"].sort()
# Re-open and verify every written PNG rather than trusting a screenshot call
# that could be interrupted or leave a zero-byte artifact.
manifest["image_checksums"] = {}
for name in manifest["screenshots"]:
    data = (OUT / name).read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n", ("invalid PNG", name)
    assert len(data) >= 33 and data[12:16] == b"IHDR", ("truncated PNG", name)
    w, h = struct.unpack(">II", data[16:24])
    assert w > 0 and h > 0, ("invalid PNG dimensions", name, w, h)
    manifest["image_checksums"][name] = {
        "width": w, "height": h, "sha256": hashlib.sha256(data).hexdigest()
    }
(OUT / "manifest.json").write_text(
    json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print("visual audit complete:", len(manifest["screenshots"]), "PNG images")
