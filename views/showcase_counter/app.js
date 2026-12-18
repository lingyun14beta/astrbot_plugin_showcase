// ChatUI 消息交互组件：数据来自 Python 的 event.view_result()，
// 用户操作通过 bridge.view.action() 回调到 @filter.ui_action 处理器。
const bridge = window.AstrBotPluginView;
const context = await bridge.ready();
const view = bridge.view;

const countEl = document.querySelector("#count");
const labelEl = document.querySelector("#label");
const errorEl = document.querySelector("#error");
const incrementBtn = document.querySelector("#increment");
const resetBtn = document.querySelector("#reset");

function t(key, fallback) {
  return bridge.t(`views.showcase_counter.${key}`, fallback);
}

function renderLabels(locale) {
  if (locale) {
    document.documentElement.lang = locale;
  }
  labelEl.textContent = t("label", "当前计数");
  incrementBtn.textContent = t("increment", "增加 1");
  resetBtn.textContent = t("reset", "重置");
}

renderLabels(context?.locale);
bridge.onContext((nextContext) => renderLabels(nextContext?.locale));

if (view) {
  view.subscribe(({ data }) => {
    countEl.textContent = String(data?.count ?? 0);
  });
}

async function runAction(actionId, data, button) {
  if (!view) {
    errorEl.textContent = t("unavailable", "当前宿主不支持视图交互。");
    return;
  }
  errorEl.textContent = "";
  button.disabled = true;
  try {
    await view.action(actionId, data);
  } catch (failure) {
    errorEl.textContent =
      failure?.message || t("failed", "操作失败，请重试。");
  } finally {
    button.disabled = false;
  }
}

incrementBtn.addEventListener("click", () =>
  runAction("showcase:view:increment", { amount: 1 }, incrementBtn),
);
resetBtn.addEventListener("click", () =>
  runAction("showcase:view:reset", {}, resetBtn),
);
