// ChatUI 工作台页面：
// - 从工作台「＋」打开时没有 context.view，可以使用 bridge.chat.fill / send；
// - 从消息或命令打开时带 context.view，通过 view.subscribe 读取数据。
const bridge = window.AstrBotPluginView;
const context = await bridge.ready();
const view = bridge.view;

const el = {
  heading: document.querySelector("#heading"),
  description: document.querySelector("#description"),
  sessionLabel: document.querySelector("#session-label"),
  session: document.querySelector("#session"),
  fill: document.querySelector("#fill"),
  send: document.querySelector("#send"),
  note: document.querySelector("#note"),
  error: document.querySelector("#error"),
};

function t(key, fallback) {
  return bridge.t(`views.showcase_workbench.${key}`, fallback);
}

function canUseChatControls() {
  return (
    !view &&
    bridge.chat &&
    typeof bridge.chat.fill === "function" &&
    typeof bridge.chat.send === "function"
  );
}

function render(ctx) {
  document.title = t("title", "Showcase Workbench");
  el.heading.textContent = t("heading", "Showcase 工作台");
  el.description.textContent = t(
    "description",
    "演示 ChatUI 工作台常驻页面、bridge.chat.fill / send 与会话 sessionId。",
  );
  el.sessionLabel.textContent = t("session_label", "当前会话");
  el.fill.textContent = t("fill_button", "填入聊天框");
  el.send.textContent = t("send_button", "发送测试消息");
  el.session.textContent =
    ctx?.sessionId ?? t("no_session", "未打开会话");

  const enabled = canUseChatControls();
  el.fill.disabled = !enabled;
  el.send.disabled = !enabled;
  if (!view) {
    el.note.textContent = enabled
      ? t("note", "从工作台「＋」打开本页以使用 bridge.chat.fill / send。")
      : t("note", "");
  } else {
    el.note.textContent = t(
      "view_mode_note",
      "该页面由消息或命令打开，仅展示数据；从工作台「＋」打开可使用聊天控制。",
    );
  }
}

render(context);
bridge.onContext((nextContext) => render(nextContext));

if (view) {
  view.subscribe(({ data }) => {
    if (data?.note) {
      el.note.textContent = data.note;
    }
  });
}

async function runChatAction(button, action, text) {
  el.error.textContent = "";
  button.disabled = true;
  try {
    const result = await action(text);
    el.note.textContent = JSON.stringify(result);
  } catch (failure) {
    el.error.textContent = failure?.message || t("failed", "操作失败，请重试。");
  } finally {
    button.disabled = !canUseChatControls();
  }
}

el.fill.addEventListener("click", () =>
  runChatAction(
    el.fill,
    (text) => bridge.chat.fill(text),
    t("fill_text", "Showcase 工作台测试：请忽略这条填入。"),
  ),
);

el.send.addEventListener("click", () =>
  runChatAction(
    el.send,
    (text) => bridge.chat.send(text),
    t("send_text", "请回复：Showcase 工作台测试成功。"),
  ),
);
