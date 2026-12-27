/**
 * Reads the visible pre-match prices from an open BetKing match page and returns them as JSON.
 * Run it in the browser on that page. It opens tabs and market headings, and never clicks a price.
 */
await (async () => {
  const TABS = ['Головні', 'Кутові', 'Попередження', 'Додатково'];
  const WANTED = /^(Перемога|Тотал|Подвійний шанс|Обидві команди заб.ють|Тотал кутових|Кутові 1x2|Тотал карток|Картки 1[xх]2|Тотал ударів|Тотал ударів в площину|Пенальті у матчі|.+ Тотал голів|.+ - Тотал кутових|.+ Тотал карток)$/i;
  const HALF = /тайм/i;
  const pause = (time) => new Promise((resolve) => setTimeout(resolve, time));

  /** Walks through the page together with its shadow roots. */
  function* elements(root) {
    for (const element of root.querySelectorAll('*')) {
      yield element;
      if (element.shadowRoot) yield* elements(element.shadowRoot);
    }
  }
  const byClass = (root, name) => [...elements(root)].filter((element) => String(element.className).split(/[\s-]/).includes(name));
  const text = (element) => element.textContent.replace(/\u00a0/g, ' ').trim();
  const boxes = () => byClass(document, 'EventDetailsMarketBoxContainer').flatMap((box) => {
    const title = byClass(box, 'EventDetailsMarketName')[0];
    return title && WANTED.test(text(title)) && !HALF.test(text(title)) ? [{ box, name: text(title) }] : [];
  });
  const prices = (box) => byClass(box, 'OddBoxContent').map((odd) => [
    byClass(odd, 'OddLabel').map(text).join(' '), Number(byClass(odd, 'OddValue').map(text)[0]),
  ]);

  const markets = {};
  for (const tab of TABS) {
    const button = [...elements(document)].find((element) => element.tagName === 'BUTTON' && text(element) === tab);
    if (!button) continue;
    button.click();
    await pause(1500);
    for (const { box } of boxes()) {
      if (!prices(box).length) byClass(box, 'EventDetailsMarketHeader')[0]?.click();
    }
    await pause(1500);
    for (const { box, name } of boxes()) {
      if (prices(box).length) markets[name] = prices(box);
    }
  }
  const [event] = byClass(document, 'EventDetailsMarketsContainer').map((element) => element.parentElement);
  const clock = event ? /\b\d{1,2}:\d{2}\b/.exec(event.textContent.replace(/\s+/g, ' ')) : null;
  return JSON.stringify({ url: location.href, captured_at: new Date().toISOString(), kickoff_clock: clock?.[0] ?? null, markets });
})()
