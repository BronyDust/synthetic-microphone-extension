// Работает в изолированном мире расширения. Объекты между мирами не передаются,
// а DOM общий — поэтому адрес аудио публикуется отдельным узлом. Это именно
// <script>, а не атрибут на <html>: React сверяет <html> с серверной разметкой
// и ругается на hydration mismatch, а лишние узлы пропускает молча.
const publish = () => {
  if (!document.documentElement) {
    setTimeout(publish, 0);
    return;
  }
  const node = document.createElement('script');
  node.id = 'fake-mic-audio';
  node.type = 'application/json';
  node.textContent = chrome.runtime.getURL('audio/capital.wav');
  document.documentElement.insertBefore(node, document.documentElement.firstChild);
};

publish();
