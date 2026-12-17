// 웍스 메일 발송: 붙여넣기 한 번 -> 본문만 14px -> 글자 단위 대조, 서명, 굵게, 받는 사람·참조가 명단과 정확히 같은지 확인 -> 통과할 때만 보내기
const M = __MAIL__;
const SEND = __SEND__;
const step = [];
// Aside가 클릭 직후의 sleep()을 건너뛰게 바뀌어서(2026-12) 실제로 기다리는 타이머를 쓴다
const wait = ms => new Promise(r => setTimeout(r, ms));
// 남아 있는 메일쓰기 창은 묻지 않고 강제로 닫는다. 어떤 확인 창도 '예'로 답하지 않는다 (예전에 '예' 자동 응답으로 남은 창이 발송된 일이 있음)
for (const t of (await listBrowserTabs()).filter(t => /write\/popup/.test(t.url || ''))) { const x = await attachBrowserTab(t.targetId); x.on('dialog', d => (d.type() === 'beforeunload' ? d.accept() : d.dismiss())); try { await closeTab(x); } catch (e) { try { await x.close(); } catch (e2) {} } }
await wait(800);
// 메일함 열기. 로그인이 풀려 있으면 저장된 값으로 채워진 경우에만 [로그인] 버튼을 누른다 (값을 입력하거나 읽지 않는다)
const pm = await openTab('https://mail.worksmobile.com/'); await wait(3000);
if (!/^mail\.worksmobile\.com$/.test(new URL(pm.url()).host)) {   // 메일함이 아니면 로그인 화면으로 본다
  const ls = await snapshot(pm, { interactive: true });
  const filled = /textbox "아이디 입력"[^\n]*: "/.test(ls.tree) && /textbox "비밀번호 입력"[^\n]*: "/.test(ls.tree);
  if (!filled) throw new Error('로그인 필요: 자동 채움 안 됨');
  await pm.getByRole('button', { name: '로그인', exact: true }).click(); await wait(5000);
  if (!/mail\.worksmobile\.com\/w\//.test(pm.url())) throw new Error('로그인 실패');
}
await pm.getByRole('link', { name: '메일쓰기', exact: true }).first().click(); await wait(2000);
let ws = []; for (let k = 0; k < 20; k++) { ws = (await listBrowserTabs()).filter(t => /write\/popup/.test(t.url || '')); if (ws.length) break; await wait(500); }
if (ws.length !== 1) throw new Error('메일쓰기 창 개수 ' + ws.length);
const pw = await attachBrowserTab(ws[0].targetId);
// 보내는 주소 고르기 (M.from이 있을 때)
if (M.from) {
  await pw.getByRole('textbox', { name: '보내는 주소' }).click(); await wait(800);
  await pw.getByRole('link', { name: M.from, exact: true }).first().click(); await wait(1000);
}
const fromNow = await pw.getByRole('textbox', { name: '보내는 주소' }).inputValue();
const nameNow = await pw.getByRole('textbox', { name: '보내는 이름' }).inputValue();
const body = pw.frameLocator('iframe').first().locator('body');
// M.sign: 웍스 서명 메뉴에서 그 이름의 서명으로 바꾼다 (개인 명함 대신). 편집기에서 지우면 보낼 때 다시 붙으므로 메뉴로 바꾼다
let signSwitched = !M.sign;
if (M.sign) {
  // 웍스가 버튼 이름을 '서명 서명'으로 바꿔서(2026-12) 이름 대신 title로 찾는다
  await pw.locator('button[title="서명"]').first().click(); await wait(800);
  await pw.getByRole('link', { name: M.sign, exact: true }).first().click(); await wait(1200);
  const st = await body.evaluate(b => { const s = b.querySelector('[data-workseditor=sign-content]'); return s ? s.textContent.replace(/\s+/g, ' ').trim() : ''; });
  signSwitched = st.includes(M.sign) && st.length < M.sign.length + 40;
}
const signBefore = await body.evaluate(b => { const s = b.querySelector('[data-workseditor=sign-content]'); return s ? s.textContent : null; });
// 받는 사람, 참조: 쉼표로 여러 주소. 주소마다 하나씩 넣는다
const listOf = s => [...new Set(String(s || '').split(',').map(x => x.trim()).filter(Boolean))];
const TO = listOf(M.to), CC = listOf(M.cc);
if (!TO.length || [...TO, ...CC].some(a => !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(a))) throw new Error('받는 사람 주소 형식 오류');
// 주소를 다 넣고 잠시 기다린 뒤 Enter (바로 누르면 마지막 글자가 빠진 칩이 생김, 2026-12 확인)
const fillBox = async (name, list) => { const box = pw.getByRole('combobox', { name }); for (const a of list) { await box.click(); await box.fill(a); await wait(700); if ((await box.inputValue()) !== a) { await box.fill(''); await box.pressSequentially(a, { delay: 30 }); await wait(700); } await box.press('Enter'); await wait(500); } };
await fillBox('받는사람', TO);
if (CC.length) await fillBox('참조', CC);
await wait(500);
await pw.getByRole('textbox', { name: '제목' }).fill(M.subject);
await body.click({ position: { x: 5, y: 5 } }); await pw.keyboard.press('Control+Home');
// M.html이 있으면 디자인 보고서(HTML)를 붙여넣는다(글자 크기·굵게는 보고서 안에 이미 들어 있음)
const HTML = M.html || '';
const handled = await body.evaluate((b, [text, html]) => { const dt = new DataTransfer(); if (html) dt.setData('text/html', html); dt.setData('text/plain', text); const ev = new ClipboardEvent('paste', { clipboardData: dt, bubbles: true, cancelable: true }); const n = b.ownerDocument.getSelection().anchorNode; (n && n.nodeType === 3 ? n.parentElement : (n || b)).dispatchEvent(ev); return ev.defaultPrevented; }, [M.text, HTML]);
await wait(800);
// 본문 줄만 선택해서 14px
if (!HTML) {
await body.evaluate(b => { const s = b.querySelector('[data-workseditor=sign-content]'); const kids = [...s.parentElement.children]; const si = kids.indexOf(s); let last = si - 1; while (last > 0 && !kids[last].textContent.trim()) last--; const r = b.ownerDocument.createRange(); r.setStartBefore(kids[0].firstChild || kids[0]); r.setEndAfter(kids[last].lastChild || kids[last]); const sel = b.ownerDocument.getSelection(); sel.removeAllRanges(); sel.addRange(r); });
await pw.getByRole('button', { name: /^크기/ }).click();
await pw.getByRole('link', { name: '가나다(14px)', exact: true }).click();
await wait(500);
}
// M.bold(예: '■')로 시작하는 줄만 하나씩 선택해서 굵게 (편집기 단축키 Ctrl+B)
const BOLD = HTML ? '' : (M.bold || '');
const boldIdx = BOLD ? await body.evaluate((b, p) => { const s = b.querySelector('[data-workseditor=sign-content]'); const kids = [...s.parentElement.children]; return kids.slice(0, kids.indexOf(s)).map((k, i) => k.textContent.replace(/[ \s]+/g, ' ').trim().startsWith(p) ? i : -1).filter(i => i >= 0); }, BOLD) : [];
for (const i of boldIdx) {
  await body.evaluate((b, i) => { const s = b.querySelector('[data-workseditor=sign-content]'); const k = [...s.parentElement.children][i]; const r = b.ownerDocument.createRange(); r.selectNodeContents(k); const sel = b.ownerDocument.getSelection(); sel.removeAllRanges(); sel.addRange(r); }, i);
  await pw.keyboard.press('Control+b'); await wait(150);
}
const weights = await body.evaluate((b, idx) => { const s = b.querySelector('[data-workseditor=sign-content]'); const kids = [...s.parentElement.children].slice(0, [...s.parentElement.children].indexOf(s)); const w = k => { const els = [k, ...k.querySelectorAll('*')].filter(e => [...e.childNodes].some(c => c.nodeType === 3 && c.textContent.trim())); return els.length ? Math.min(...els.map(e => +getComputedStyle(e).fontWeight || 400)) : 400; }; return { bold: idx.map(i => w(kids[i])), others: kids.map((k, i) => idx.includes(i) || !k.textContent.trim() ? 0 : w(k)).filter(x => x >= 600).length }; }, boldIdx);
await body.evaluate(b => b.ownerDocument.getSelection().removeAllRanges());
// 확인
const r = await body.evaluate(b => { const sign = b.querySelector('[data-workseditor=sign-content]'); if (!sign) return { err: '서명 없음' }; const kids = [...sign.parentElement.children]; const si = kids.indexOf(sign); const els = kids.slice(0, si).flatMap(k => [k, ...k.querySelectorAll('*')]).filter(e => [...e.childNodes].some(c => c.nodeType === 3 && c.textContent.trim())); return { lines: kids.slice(0, si).map(k => k.textContent), signText: sign.textContent, sizes: [...new Set(els.map(e => getComputedStyle(e).fontSize))], fonts: [...new Set(els.map(e => getComputedStyle(e).fontFamily.split(',')[0]))] }; });
const clean = a => { a = a.map(x => x.replace(/ /g, ' ').replace(/​/g, '').replace(/\s+$/, '')); while (a.length && !a[a.length - 1]) a.pop(); while (a.length && !a[0]) a.shift(); return a; };
const got = clean(r.lines || []), exp = clean(M.text.split('\n'));
let diff = -1; for (let i = 0; i < Math.max(got.length, exp.length); i++) if (got[i] !== exp[i]) { diff = i; break; }
// HTML 모드: 표 안 줄바꿈은 편집기마다 달라 공백을 뺀 글자 전체로 한 글자씩 대조하고, 보고서 머리(남색 배경)가 살아 있는지 본다
let html = null;
if (HTML) {
  html = await body.evaluate((b, h) => { const sign = b.querySelector('[data-workseditor=sign-content]'); const kids = [...sign.parentElement.children]; const g = kids.slice(0, kids.indexOf(sign)).map(k => k.textContent).join('').replace(/[\s ​]+/g, ''); const d = b.ownerDocument.createElement('div'); d.innerHTML = h; const e = d.textContent.replace(/[\s ​]+/g, ''); let i = 0; while (i < g.length && g[i] === e[i]) i++; const navy = [...b.querySelectorAll('table, div, td')].some(t => { const c = getComputedStyle(t); return c.backgroundColor === 'rgb(31, 58, 95)' || c.borderLeftColor === 'rgb(31, 58, 95)' || (c.color === 'rgb(31, 58, 95)' && parseFloat(c.fontSize) >= 20); }); return { same: g === e, at: i, len: g.length + '/' + e.length, got: g.slice(i, i + 20), exp: e.slice(i, i + 20), navy, styled: b.querySelectorAll('[style]').length }; }, HTML);
  diff = html.same ? -1 : html.at;
  got.length = 0; got.push(html.got); exp.length = 0; exp.push(html.exp);
}
const snap = await snapshot(pw, { interactive: true });
const chips = (snap.tree.match(/link "수정"/g) || []).length;
const subjOK = (await pw.getByRole('textbox', { name: '제목' }).inputValue()) === M.subject;
// 칩 글자: 개인은 '주소', 그룹은 '주소 인원수'(예: etc_1@... 23)로 보인다
// Aside 스냅숏은 긴 글자를 잘라 보여 준다(2026-12 확인: '…co.k'). 그래서 칩 글자는 화면 DOM에서 직접 읽는다(본문은 iframe이라 섞이지 않음)
const headText = await pw.evaluate(() => document.body.innerText);
const allIn = [...TO, ...CC].every(a => headText.includes(a));
const checks = { 붙여넣기처리: handled, 본문일치: diff < 0, 본문줄: got.length + '/' + exp.length, 서명그대로: r.signText === signBefore, 글자크기14: r.sizes && r.sizes.length === 1 && r.sizes[0] === '14px', 글꼴: r.fonts, 받는사람확인: chips === TO.length + CC.length && allIn, 받는사람수: TO.length + '+' + CC.length + '/' + chips, 제목일치: subjOK, 보내는주소: fromNow, 보내는이름: nameNow, 보내는주소일치: !M.from || fromNow === M.from, 굵게: boldIdx.length + '줄', 굵게확인: weights.bold.every(x => x >= 600) && weights.others === 0, 보고서모양: HTML ? html.navy + ', 모양 지정 ' + html.styled + '곳, 글자 ' + html.len : '-' };
console.log(JSON.stringify(checks));
if (diff >= 0) console.log(HTML ? '첫 차이 글자' : '첫 차이 줄', diff, JSON.stringify(String(HTML ? got[0] : got[diff]).slice(0, 50)), '/', JSON.stringify(String(HTML ? exp[0] : exp[diff]).slice(0, 50)));
checks.서명바꿈 = signSwitched;
console.log(JSON.stringify({ 서명: M.sign || '(기본)', 서명바꿈: signSwitched, 서명내용: String(r.signText || '').replace(/\s+/g, ' ').trim().slice(0, 40) }));
const pass = handled && diff < 0 && checks.서명그대로 && (HTML ? html.navy : checks.글자크기14) && checks.받는사람확인 && subjOK && checks.보내는주소일치 && (HTML || checks.굵게확인) && signSwitched;
// 보내지 않을 때는 채운 메일쓰기 창을 묻지 않고 바로 닫는다 (남겨 두지 않는다)
// 받는 사람 칩을 먼저 모두 지워 혹시 창이 남아도 아무에게도 갈 수 없게 한 뒤 닫고, 닫혔는지 최대 10초 확인
const discard = async () => {
  pw.on('dialog', d => { console.log('창 닫기 확인 창: ' + d.type() + ' / ' + String(d.message()).slice(0, 80)); return d.type() === 'beforeunload' ? d.accept() : d.dismiss(); });   // 나가기 확인만 수락(받는 사람은 이미 지움). 보내기 확인 등은 거절
  // 웍스의 '페이지 나가기' 확인이 창을 붙잡지 않게 미리 끈다
  try { await pw.evaluate(() => { window.onbeforeunload = null; window.addEventListener('beforeunload', e => e.stopImmediatePropagation(), true); }); } catch (e) {}
  for (let k = 0; k < 80; k++) { const del = pw.getByRole('link', { name: '삭제', exact: true }); if (!(await del.count())) break; try { await del.first().click(); } catch (e) { break; } await wait(120); }
  try { await closeTab(pw); } catch (e) { try { await pw.evaluate(() => window.close()); } catch (e2) {} }
  let left = 1; for (let k = 0; k < 10 && left; k++) { await wait(1000); left = (await listBrowserTabs()).filter(t => /write\/popup/.test(t.url || '')).length; }
  console.log('메일쓰기 창 닫음(보내지 않음, 받는 사람 지움), 남은 창', left);
};
if (!pass) { console.log('확인 실패: 보내지 않음'); await discard(); }
else if (!SEND) { console.log('확인 통과 (보내지 않는 시험 실행)'); await discard(); }
else {
  await pw.getByRole('button', { name: '임시저장', exact: true }).click(); await wait(1200);
  await pw.getByRole('button', { name: '보내기', exact: true }).first().click(); await wait(2500);
  // 메일링리스트 주소로 보낼 때 웍스가 띄우는 경고 창: 그 문구일 때만 [확인]
  if (M.from && (await listBrowserTabs()).some(t => /write\/popup/.test(t.url || ''))) {
    const ds = await snapshot(pw, { interactive: true });
    if (ds.tree.includes('메일링리스트 주소로 하여 발송하시겠습니까')) { await pw.getByRole('button', { name: '확인', exact: true }).last().click(); await wait(3000); }
  }
  const left = (await listBrowserTabs()).some(t => /write\/popup/.test(t.url || ''));
  console.log(left ? '보내기 실패: 메일쓰기 창이 남아 있음' : '보냄');
}
