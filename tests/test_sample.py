"""예시 데이터 화면(dist/index.html) 시나리오 테스트 58개와 시인성 점검. test_real.py의 시나리오를 예시 데이터(data/data.sample.json) 값으로 옮겼다.
  python build.py sample && python tests/test_sample.py
예시 데이터: 18팀(가팀~러팀), 1사업부 가~라팀, 센터 마~아팀, 2사업부 자~타팀, 3사업부 파~너팀, 더팀과 러팀은 사업부 미지정(확인 담당은 주인팀장).
시작 상태: 지난 주(11월 3주) 미제출 바팀, 타팀, 러팀과 입력 팀(나팀)을 뺀 14팀이 제출. 화면 동작을 바꾸면 이 테스트도 함께 고친다."""
import asyncio, re, json, os, tempfile
from playwright.async_api import async_playwright
import pathlib
ROOT = pathlib.Path(__file__).resolve().parent.parent
URL = (ROOT / 'dist/index.html').as_uri()   # 예시 데이터 화면 기준 시나리오 테스트 (python build.py sample 먼저)
R = []
def ck(name, cond, info=''):
    R.append((name, bool(cond))); print(('PASS ' if cond else 'FAIL ') + name + ((' | ' + str(info)) if info != '' and not cond else ''))
AUDIT = (ROOT / 'tests/audit.js').read_text(encoding='utf-8')
async def main():
    async with async_playwright() as p:
        import os, shutil
        exe = os.environ.get('CHROME') or shutil.which('google-chrome') or shutil.which('chrome')   # 없으면 playwright 기본 브라우저
        b = await p.chromium.launch(**({'executable_path': exe} if exe else {}), args=['--no-sandbox'])
        ctx = await b.new_context(viewport={'width':1360,'height':900}, accept_downloads=True)
        pg = await ctx.new_page()
        errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.add_init_script("window.__href=[]; const _c = HTMLAnchorElement.prototype.click; HTMLAnchorElement.prototype.click = function(){ if ((this.href||'').startsWith('mailto:')){ window.__href.push(this.href); return; } return _c.call(this); };")
        w = lambda ms=150: pg.wait_for_timeout(ms)
        ev = pg.evaluate
        audits = {}
        async def audit(name): audits[name] = await ev(AUDIT)
        async def to(i):
            ui = await pg.locator('[data-act=next]').count() > 0
            while await ev('S.active.stage') < i:
                if ui: await pg.click('[data-act=next]')
                else: await ev('A.next(); render()')
                await w(50)
            while await ev('S.active.stage') > i:
                if ui: await pg.click('[data-act=prev]')
                else: await ev('A.prev(); render()')
                await w(50)
        async def ph(k): await pg.click(f'.ph[data-k={k}]'); await w()
        async def box(tp):
            if not await pg.locator(f'details.mbox[data-tg=mo_{tp}]').evaluate('e => e.open'): await pg.locator(f'details.mbox[data-tg=mo_{tp}] > summary').click(); await w()
        tmp = tempfile.mkdtemp()
        await pg.goto(URL); await w(700)

        # ---- 구조와 일정 ----
        ck('01 제목용 서체 적용', await ev("document.fonts.check('700 20px \"Gmarket Sans\"')"))
        ck('02 v6.2 2단계: 안건 기입, 출력과 본부미팅', await pg.locator('.ph .nm').all_inner_texts() == ['안건 기입', '출력과 본부미팅'])
        tm = await pg.locator('.ph .tm').all_inner_texts()
        ck('03 단계별 시각과 담당: 금 10시 각 팀장, 월 8시 최종 공유', tm == ['금 10:00까지, 각 팀장', '월 08:00 최종 공유, 주인팀장'], tm)
        ck('04 처음에는 1단계가 열려 있고, 가운데 사업부별 제출 현황판(O 14 / X 4)', await pg.locator('.sheet h2').inner_text() == '1. 안건 기입' and '제출 14/18팀, 미제출 4팀' in await pg.locator('.ph').nth(0).inner_text() and '출력 전, 미팅 요약 0건' in await pg.locator('.ph').nth(1).inner_text() and await pg.locator('.oxb .ox.o').count() == 14 and await pg.locator('.oxb .ox.x').count() == 4 and '입력 마감 11/20(금) 10:00' in await pg.locator('.flow-h').inner_text())
        await audit('1 안건 기입')

        # ---- 1단계: 현황판과 한 칸 입력, 메일 없음 ----
        ck('05 1단계에는 현황판, 입력, 자동 메일 3통(화 취합 요청, 목 리마인드 1차, 금 리마인드 2차)', await pg.locator('.tb').count() == 18 and await pg.locator('.tb.no').count() == 4 and await pg.locator('.mbox > summary b').all_inner_texts() == ['화 10:00 취합 요청', '목 15:00 리마인드 1차', '금 10:00 리마인드 2차'] and '1사업부, 가 사업부장' in await pg.locator('.tb', has_text='가팀').inner_text())
        ck('06 입력은 안건마다 한 칸: 현황, 원인, 대응, 상세 칸 없음', await pg.locator('.draft').count() == 1 and await pg.locator('.draft textarea.one').count() == 1 and await pg.locator('[data-in=now],[data-in=cause],[data-in=plan]').count() == 0 and await pg.locator('.draft .f').count() == 0 and await pg.locator('.fbin').count() == 0 and '예시 품목 2' in await pg.locator('.draft textarea.one').input_value())
        # 예시 데이터에서 지난 주(11월 3주) 피드백은 가팀에만 있다. 입력 팀(나팀)에는 피드백이 없어 가팀을 골라 확인하고 나팀으로 돌아온다
        await pg.locator('.tb', has_text='가팀').click(); await w()
        ck('07 지난 주 본부미팅 피드백을 입력 화면 위에 참고로 보여 줌(쓰는 칸은 없음, 피드백이 있는 가팀 기준)', '예시 품목 1: 남은 기간 계획을 일자별로 정리해 다음 주에 보고 (예시)' in await pg.locator('.lastfb').inner_text() and await pg.locator('.lastfb textarea').count() == 0)
        await pg.locator('.tb', has_text='나팀').click(); await w()
        await pg.locator('.draft textarea.one').fill('예시 품목 2 목표 달성 계획 확정\n11/20 예시 홍보 예정, 대상은 예시 거래처 전체'); await pg.click('[data-act=submit]'); await w()
        ck('08 한 칸에 적고 바로 제출(15/18팀)', '제출 완료' in await pg.locator('.state').first.inner_text() and '제출 15/18팀' in await pg.locator('.ph').nth(0).inner_text() and await pg.locator('.err').last.inner_text() == '', await pg.locator('.err').last.inner_text())
        await pg.locator('.tb', has_text='바팀').click(); await w()
        await pg.click('[data-act=add][data-c=kpi]'); await w(); await pg.click('[data-act=submit]'); await w(); e1 = await pg.locator('.err').last.inner_text()
        ck('09 제목이 비었거나 분류를 비워 두면 제출을 막고 알려 줌', '안건을 쓰거나 없음' in e1 or '제목이 빈' in e1, e1)
        await pg.locator('.draft [data-act=del]').click(); await w()
        # 09-1 맨 위 '이번 주 전체 없음': 써 둔 안건이 있으면 지울지 묻고, 모든 분류를 없음으로 한 뒤 바로 제출 가능
        await ev("(() => { window.__a0 = JSON.stringify(S.active); window.__t0 = S.inTeam; })()")
        await pg.locator('.tb', has_text='가팀').click(); await w()
        n0 = await pg.locator('.draft').count(); asked = []
        pg.once('dialog', lambda d: (asked.append(d.message), asyncio.ensure_future(d.accept())))
        await pg.check('[data-ch=noneAll]'); await w()
        st = await ev("(() => { const n = S.inTeam; return [S.active.items.filter(i => i.team === n).length, S.cats.every(c => S.active.none[n][c.id])]; })()")
        await pg.locator('[data-act=submit]').first.click(); await w(); ok = '제출 완료' in await pg.locator('.state').first.inner_text()
        ck('09-1 맨 위 이번 주 전체 없음: 안건을 지울지 묻고, 모든 분류 없음으로 바로 제출', n0 > 0 and len(asked) == 1 and st == [0, True] and ok and await pg.locator('.allnone.on').count() == 1 and await pg.locator('.in-cat [data-ch=none]:checked').count() == 4, [n0, asked, st, ok])
        await ev("(() => { S.active = JSON.parse(window.__a0); S.inTeam = window.__t0; render(); })()"); await w()

        # ---- 금 10:00 마감: 출력과 본부미팅으로 넘어감, 사업부별 현황판 O/X ----
        await to(1); await w()
        ck('10 금 10:00이 되면 기입 마감, 화면이 2단계 출력과 본부미팅(보고서)으로 따라감', await ev('S.tab') == 'mtg' and await pg.locator('.sheet h2').inner_text() == '2. 출력과 본부미팅' and await pg.locator('.ph.now .nm').inner_text() == '출력과 본부미팅' and await pg.locator('.rpt').count() == 1)
        xs = sorted(await pg.locator('.oxb .ox.x').all_inner_texts())
        ck('11 현황판 X: 미제출 3팀(바팀, 타팀, 러팀)', [x[1:] for x in xs] == ['러팀', '바팀', '타팀'], xs)
        mr = await ev("mailOf('rem2')"); mo = await ev("mailOf('open')")
        ck('12 리마인드 2차: 미완료 부서 목록과 마감 시각, 본부미팅알람 명의', mr['subject'] == '[리마인드 2차] 11월 4주차 본부미팅 아젠다 취합 요청 건_11/20(금) 10:00' and mr['body'].startswith('팀장님 안녕하세요.' + chr(10) + '본부미팅알람입니다.') and '[미완료 부서] 3팀 / 전체 18팀' in mr['body'] and ' - 바팀 (센터 나 센터장)' in mr['body'] and mr['body'].rstrip().endswith('본부미팅알람 올림'), (mr['subject'], mr['body'][:200]))
        ck('12-1 화요일 취합 요청: 팀장 전원, 본부장님 피드백 안내', mo['subject'] == '[요청] 11월 4주차 본부미팅 아젠다 취합 요청의 건_11/20(금) 10:00까지' and '본부장님 피드백도 함께 보이니' in mo['body'] and '10:00까지)' in mo['body'] and '사번으로 로그인' in mr['body'] and mo['n'] == 18, mo['subject'])
        r0 = await ev("Object.keys(S.active.resv || {}).sort().join(',')")
        await ev("(A.resv({i: 'rem2'}), render(), 1)"); await w()
        ck('14 자동 메일 5통은 새 주차에 자동 예약, 리마인드 2차만 이번 주 보류 가능', r0 == 'final,open,rem1,rem2,rep1' and await ev("Object.keys(S.active.resv).sort().join(',')") == 'final,open,rem1,rep1', r0)
        await ev("(A.resv({i: 'rem2'}), render(), 1)"); await w()
        await audit('2 출력과 본부미팅')
        # 사업부장 코멘트·제외는 화면 단계가 없어졌으므로 데이터로 넣고, 보고서·메일 반영만 확인한다
        await ev("""() => { const l = S.active.label, all = itemsOf(l), f = s => all.find(x => JSON.stringify(x).includes(s)).id; S.edits[l] = S.edits[l] || {}; S.edits[l][f('예시 협력사 11')] = {inc: false}; S.edits[l][f('예시 품목 10')] = {memo: '목표 2안으로 보고 (예시)'}; render(); }""")
        await w()
        rpt = await pg.locator('.rpt').inner_text()
        ck('15 보고서가 화면에 바로: 확인 필요 유형별 묶음, 사업부장 코멘트 반영, 뺀 안건 빠짐', '본부장님 확인 필요' in rpt and '사업부장 코멘트: 목표 2안으로 보고 (예시)' in rpt and '예시 협력사 11' not in rpt and '1차 취합본' in rpt)
        tt = await ev("[tidyTitle('예시 자문 : 12/4 (금) 9:00~'), tidyTitle('예시 대상자 발생으로 보고 드리겠습니다.(담당)'), tidyTitle('예시 회의(매주 월요일) 및 자문'), tidyTitle('예시 교체판매 진행의 건 - 1차 자문 완료 후 대기'), tidyTitle('가'.repeat(40)).length]")
        ck('15-1 확인 필요 표 제목 정리: 괄호·콜론 뒤·끝말 걷고 31자 이내', tt == ['예시 자문', '예시 대상자 발생', '예시 회의 및 자문', '예시 교체판매 진행의 건', 31], tt)
        mm = await pg.evaluate("[monOf('2026-12-08'), monOf('2026-12-07'), monOf('2026-12-13'), (() => { const m = S.active.meeting; S.active.meeting = '2026-12-08'; const d = deadline(); S.active.meeting = m; return d; })()]")
        ck('15-2 본부미팅이 화요일로 미뤄져도 입력 마감은 그 주 금요일', mm == ['2026-12-07', '2026-12-07', '2026-12-07', '2026-12-04'], mm)
        await pg.select_option('[data-ch=role]', 'lead'); await pg.select_option('[data-ch=roleTeam]', '카팀'); await w()
        ck('22 팀장 화면: 보고서는 보이고 메일·설정·시점 버튼 없음', await pg.locator('.rpt').count() == 1 and await pg.locator('.mbox').count() == 0 and await pg.locator('.top .tab').all_inner_texts() == ['이번 주', '히스토리'] and await pg.locator('[data-act=next]').count() == 0)
        await ph('in'); ck('23 팀장 화면 1단계: 본인 입력만 (제출 버튼 위아래 2개)', await pg.locator('.tb').count() == 0 and await pg.locator('[data-act=submit]').count() == 2 and await pg.locator('.draft textarea.one').count() >= 1)
        await audit('1 안건 기입(팀장)')
        await pg.select_option('[data-ch=role]', 'head'); await w()
        await ph('mtg'); await to(2); await w()
        body = (await ev("mailOf('rep1')"))['body'].replace(chr(160), ' '); lines = body.split('\n')   # 들여쓰기는 웍스용 줄바꿈 없는 공백
        heads = ['■ 중점과제', '■ KPI(제품/매출)', '■ 핵심역량(도입/계약/파트너사)', '■ 인재육성(본부 내 인력 이슈)']
        ck('26 1차 완료 공유 메일(금 14:00) 글 양식(인사, 회신 기한, 취합링크, 분류 제목, 본부미팅알람 올림)', lines[0] == '사업부장님, 센터장님 안녕하세요.' and '11월 4주차 본부 미팅 아젠다 1차 취합 내용을 아래와 같이 보고 드립니다.' in lines and any(l.startswith('검토 후 추가 또는 삭제가 필요한 의제가 있으시면, 월요일(23일) 오전 7시까지') for l in lines) and '[취합링크]' in lines and [l for l in lines if l.startswith('■ ')] == heads and all(lines[i + 1] == '' for i, l in enumerate(lines) if l.startswith('■ ')) and body.rstrip().endswith('이상입니다.' + chr(10) * 3 + '본부미팅알람 올림'), [l for l in lines if l.startswith('■ ')])
        ck('27 한 칸에 적은 내용이 메일에 그대로(N) 제목 / 사업부장, - 내용), 뺀 안건은 빠짐', any(re.match(r'^ \d+\) 예시 품목 2 / 가 사업부장$', l) for l in lines) and '  - 예시 품목 2 목표 달성 계획 확정' in lines and '  - 11/20 예시 홍보 예정, 대상은 예시 거래처 전체' in lines and '예시 협력사 11' not in body and any(re.match(r'^\d\) 과제 A$', l) for l in lines) and '※ 미제출 3팀' in body, [l for l in lines if '예시 품목 2' in l or '예시 홍보' in l or '과제 A' in l])
        html = await ev("mailHtml(mailOf('rep1').body)")
        fm = await ev("mailOf('final')")
        ck('26-1 월요일 최종 완료 공유: 회신 요청 없이 최종본', fm['subject'] == '[보고] 11월 4주차 본부미팅 아젠다 최종 완료 공유의 건' and '최종 아젠다를 아래와 같이 공유 드립니다' in fm['body'] and '회신 부탁' not in fm['body'] and '■ 중점과제' in fm['body'].replace(chr(160), ' '), fm['subject'])
        ck('26-2 1차·최종 공유 메일 본문은 디자인 보고서(HTML)', '본부장님 확인 필요' in (await ev("mailOf('rep1').html")) and '최종본' in (await ev("mailOf('final').html")))
        bold = html.count('font-weight:700">')
        ck('28 서식: ■ 분류 제목, N) 줄, ① 줄은 굵게', 'font-weight:700">■ 중점과제</div>' in html and any(('font-weight:700">' + x) in html for x in ['1) 과제 A', '2) 과제 A']) and bold >= 20, bold)
        ck('29 출력과 본부미팅 화면에는 메일 칸 없음 (메일은 정해진 시각에 자동 발송)', await pg.locator('.sheet .mbox').count() == 0 and await pg.locator('.rpt').count() == 1 and '11월 4주차 본부미팅 결과' in await pg.locator('.sheet h3').all_inner_texts())
        # 29-1 보고서 수정(사업부장·관리): 결과에서 바로 고치고 빼기, 원문은 그대로, 팀장에게는 버튼 없음
        await ev("(() => { window.__ed0 = JSON.stringify(S.edits[S.active.label] || {}); })()")
        await pg.click('[data-act=rptEd]'); await pg.wait_for_timeout(200)
        bar = await pg.locator('.rebar').count(); t0 = await pg.locator('.re-t').nth(1).input_value()
        src0 = await ev("JSON.stringify(S.active.items.map(i => [i.title, i.detail]))")
        await pg.locator('.re-t').first.fill('수정한 제목 확인'); await pg.locator('.re-x').first.fill('수정한 첫 줄' + chr(10) + '추가한 둘째 줄')
        await pg.locator('[data-act=rInc]').nth(1).click(); await pg.wait_for_timeout(200)
        await pg.click('.rebar [data-act=rptEd]'); await pg.wait_for_timeout(200)
        rt = await pg.inner_text('.rpt'); fm = await ev("mailOf('final').html")
        ck('29-1 보고서 수정: 제목·줄 고침과 빼기가 보고서·메일에 반영, 원문은 그대로', bar == 1 and '수정한 제목 확인' in rt and '추가한 둘째 줄' in rt and t0 not in rt and '수정한 제목 확인' in fm and await pg.locator('.re-t').count() == 0 and src0 == await ev("JSON.stringify(S.active.items.map(i => [i.title, i.detail]))"), [bar, t0])
        await pg.click('[data-act=rptEd]'); await pg.wait_for_timeout(200); await pg.locator('[data-act=rReset]').first.click(); await pg.wait_for_timeout(200)
        ck('29-2 원래대로 누르면 처음 내용으로', '수정한 제목 확인' not in await pg.inner_text('.rpt'))
        await ev("(() => { S.edits[S.active.label] = JSON.parse(window.__ed0); S.ui.rptEd = false; S.role = 'lead'; render(); })()")
        ck('29-3 팀장 화면에는 보고서 수정 버튼 없음', await pg.locator('[data-act=rptEd]').count() == 0 and await pg.locator('.re-t').count() == 0)
        await ev("(() => { S.role = 'head'; render(); })()")
        # 29-4 v6.1 스크롤을 내리면 보고서 버튼이 오른쪽에 떠서 따라오고, 중간에서 누르면 그 자리에서 바로 수정
        await ev('scrollTo(0, 0)'); await pg.wait_for_timeout(300)
        fab0 = await pg.locator('#rptFab.on').count()
        await ev("(() => { const r = document.querySelectorAll('.rpt [data-rid]'); r[Math.floor(r.length / 2)].scrollIntoView({block:'center'}); })()"); await pg.wait_for_timeout(400)
        fab1 = await pg.locator('#rptFab.on').count(); vis = await pg.locator('#rptFab [data-act=rptEd]').is_visible()
        rid = await ev("(() => rptAnchor().id)()")
        await pg.locator('#rptFab [data-act=rptEd]').click(); await pg.wait_for_timeout(300)
        top = await ev(f"(() => {{ const e = [...document.querySelectorAll('.rpt [data-rid]')].find(x => x.dataset.rid === {rid!r}); const r = e.getBoundingClientRect(); return r.top > 100 && r.top < innerHeight; }})()")
        ck('29-4 스크롤하면 버튼이 따라오고, 누르면 보던 안건에서 바로 수정', fab0 == 0 and fab1 == 1 and vis and await pg.locator('.re-t').count() > 0 and top and await pg.locator('#rptFab').count() == 0, [fab0, fab1, vis, top])
        await ev("(() => { S.edits[S.active.label] = JSON.parse(window.__ed0); S.ui.rptEd = false; render(); scrollTo(0, 0); })()")
        await to(3)
        await ph('in'); await pg.locator('.tb', has_text='나팀').click(); await w()
        await pg.locator('.draft textarea.one').fill('수정본: 홍보 일정 11/24로 변경'); await pg.click('[data-act=submit]'); await w()
        ck('31 1차 공유 뒤에 고치면 마감 후 제출로 표시되고 수정한 팀으로 기록', '마감 후 제출' in await pg.locator('.state').first.inner_text() and await ev("Object.keys(S.active.fix).join()") == '나팀')

        # ---- 월 08:00 최종 공유 ----
        await ph('mtg'); await to(4); await w()
        ck('32 월 08:00 최종 공유 시점: 출력과 본부미팅 화면, 보고서는 최종본', await ev('S.tab') == 'mtg' and await pg.locator('.sheet h2').inner_text() == '2. 출력과 본부미팅' and '주인팀장 주인팀장' in await pg.locator('.sheet').inner_text() and '최종본' in await pg.locator('.rpt').inner_text())   # 예시 데이터는 주인팀장 이름 자리에 '주인팀장'이 들어 있다
        ck('33 수정한 팀 안내: 주인팀장과 소통 후 해당 팀장이 출력', '최종 공유 뒤에 고친 팀: 나팀' in await pg.locator('.sheet').inner_text() and '해당 팀장이 직접 출력' in await pg.locator('.sheet').inner_text())
        await pg.click('[data-act=paper]'); await w(); ptxt = await pg.locator('.paper').inner_text(); await pg.keyboard.press('Escape'); await w()
        ck('34 보고서 보기: 최종본 표시, 코멘트 반영, 뺀 안건 빠짐, 고친 내용 반영', '목표 2안으로 보고 (예시)' in ptxt and '예시 협력사 11' not in ptxt and '최종본' in ptxt and '제출 팀' in ptxt and '수정본: 홍보 일정 11/24로 변경' in ptxt)
        await pg.click('[data-act=printed]'); await w()
        ck('35 출력 완료로 표시', '출력 완료' in await pg.locator('.sheet .state').first.inner_text() and '출력 완료, 미팅 요약 0건' in await pg.locator('.ph').nth(1).inner_text())
        ck('36 출력과 본부미팅에는 피드백 관리 칸도 메일 칸도 없고 보고서와 녹취록만', await pg.locator('.fb').count() == 0 and await pg.locator('[data-act=fbMode],[data-act=fbSet],[data-act=fbAll]').count() == 0 and await pg.locator('.mbox').count() == 0 and await pg.locator('#tr').count() == 1 and await pg.locator('text=연속관리').count() == 0)
        await to(5); await pg.click('[data-act=trSample]'); await w()
        nt = await ev("S.active.notes.map(n => [n.team, n.text.slice(0, 12)])")
        ck('37 녹취록을 넣으면 팀별 문장이 아래 요약정리에 올라옴(2건), 이름만 나온 문장 1건은 따로', [x[0] for x in nt] == ['가팀', '다팀'] and await pg.locator('.nt').count() == 2 and await pg.locator('[data-act=candAdd]').count() == 1, nt)
        await audit('4 출력과 본부미팅')
        await pg.locator('.nt textarea').first.fill('예시 품목 1 11월 목표 차이 해소 계획을 일자별로 정리해 다음 주 보고'); await w()
        await pg.locator('.nt [data-act=noteDel]').nth(1).click(); await w()   # 다팀 요약을 지운다
        await pg.click('[data-act=noteAdd]'); await w(); await pg.locator('.nt select').last.select_option('나팀'); await pg.locator('.nt textarea').last.fill('예시 품목 2 예시 메모 문장, 다음 주 다시 확인'); await w()
        await pg.click('[data-act=candAdd]'); await w()   # 마팀 문장
        ck('38 요약은 고치고, 지우고, 직접 추가할 수 있음(3건)', await pg.locator('.nt').count() == 3 and '출력 완료, 미팅 요약 3건' in await pg.locator('.ph').nth(1).inner_text())
        cp = os.path.join(tmp, '메모장_ANSI.txt'); open(cp, 'wb').write('카팀은 예시 품목 11 확보안을 금요일까지 정리해 주세요.'.encode('cp949'))
        await pg.set_input_files('#trFile', cp); await w(500)
        ck('39 메모장 ANSI 파일도 깨지지 않고 반영', await ev("S.active.notes.filter(n => n.src === '메모장_ANSI.txt').map(n => n.team + '/' + n.text.slice(0, 9)).join()") == '카팀/카팀은 예시 품목')
        await ev("window.__n0 = JSON.stringify(S.active.notes)")
        await pg.locator('#tr').fill('[나팀]\n- 예시 품목 2 계약서 2건 공유 요청(12/15까지)\n- **확인 필요** 정리\n\n【라 팀】 예시 일정 확정 예정\n[없는팀]\n- 버려질 줄'); await w()
        await pg.click('[data-act=scan]'); await w()
        ai = await ev("S.active.notes.filter(n => n.ai).map(n => n.team + '/' + n.text).join('|')")
        ck('39-1 Claude 정리본([팀] 형식)은 문장 그대로 팀별로 올라가고 모르는 팀 줄은 빠짐', ai == '나팀/예시 품목 2 계약서 2건 공유 요청(12/15까지)|나팀/확인 필요 정리|라팀/예시 일정 확정 예정' and '모르는' not in ai and '못 찾은 줄 1개' in await pg.locator('.res').inner_text(), ai)
        ck('39-2 녹취 문장의 추임새 제거', await ev("tidy('그러니까 이제 메디컬이 메디컬이 진짜 제일 많을 것 같아.')") == '메디컬이 제일 많을 것 같아.' and '[정리 규칙]' in await ev("aiPromptText()") and'[가팀]' in await ev("aiPromptText()"))
        await ev("S.active.notes = JSON.parse(window.__n0); render()"); await w()
        await pg.locator('.nt [data-act=noteOk]').first.click(); await w()
        on = [await pg.locator('.nt').first.locator('.okpill').inner_text(), await pg.locator('.nt [data-act=noteOk]').first.inner_text(), await pg.locator('.nt').first.locator('[data-act=noteDel]').count()]
        await pg.locator('.nt [data-act=noteOk]').first.click(); await w()
        off = await pg.locator('.nt [data-act=noteOk]').first.inner_text()
        ck('39-3 요약 [확정]을 누르면 확정됨과 되돌리기(삭제 없음), 되돌리기를 누르면 원래대로', on == ['확정됨', '되돌리기', 0] and off == '확정' and await pg.locator('.nt .okpill').count() == 0 and not await ev("!!S.active.notes[0].ok"), [on, off])
        nb = await ev("S.active.notes.findIndex(n => n.team === '나팀')")
        await pg.locator('.nt [data-act=noteOk]').nth(nb).click(); await w()
        ck('39-4 확정 건수 안내', '확정 1/4건' in await pg.content())
        pg.once('dialog', lambda d: asyncio.ensure_future(d.dismiss()))
        lb0 = await ev('S.active.label'); await pg.locator('[data-act=nextWeek]').last.click(); await w()
        ck('39-5 [다음 주차 진행] 버튼은 위아래 2개, 확인 창에서 취소하면 그대로', await pg.locator('[data-act=nextWeek]').count() == 2 and await ev('S.active.label') == lb0)
        await ev("S.active.atOv = {open: '2026-11-19T10:00'}; render()"); await w()
        ck('39-6 그 주만 바꾼 메일 시각이 표시됨', '(이번 주 변경)' in await ev("mqT(mqOf('open'))") and '10:00' in await ev("mqT(mqOf('open'))"))
        await ev("delete S.active.atOv; render()"); await w()
        await pg.select_option('[data-ch=role]', 'lead'); await pg.select_option('[data-ch=roleTeam]', '가팀'); await w()
        ck('40팀장 화면 4단계: 본인 팀 요약만 읽기 전용, 한 장 보기와 인쇄는 가능', await pg.locator('.nt.ro').count() == 1 and '예시 품목 1 11월 목표 차이' in await pg.locator('.nt.ro').inner_text() and await pg.locator('#tr').count() == 0 and await pg.locator('#rptHd [data-act=paper]').count() == 1 and await pg.locator('[data-act=printed]').count() == 0)
        await pg.select_option('[data-ch=role]', 'head'); await w()

        # ---- 다음 주차, 히스토리 ----
        async with pg.expect_download() as dl:
            await pg.click('.top .tab[data-k=settings]'); await w(); await pg.click('[data-act=export]')
        path = os.path.join(tmp, 'backup.json'); await (await dl.value).save_as(path)
        ck('41 설정: 사업부와 확인 담당, 데이터 내보내기', json.load(open(path, encoding='utf-8')).get('rev') == 4 and await pg.locator('.orgrow input').count() == 8 and await pg.locator('#s2').input_value() == '주인팀장')
        await audit('설정')
        await pg.click('.top .tab[data-k=now]'); await ev("S.tab = 'mtg'; render()"); await w()
        pg.once('dialog', lambda d: asyncio.ensure_future(d.accept()))
        await pg.locator('[data-act=nextWeek]').first.click(); await w(500)
        ck('42 [다음 주차 진행] 확인 후 다음 주차 시작: 11월 5주, 1단계로 돌아가고 모든 팀 미제출', '11월 5주' in await pg.locator('.flow-h b').inner_text() and await ev('S.tab') == 'in' and await ev('Object.keys(S.active.subs).length') == 0 and await ev('S.active.notes.length') == 0)
        await pg.locator('.tb', has_text='나팀').click(); await w()
        ck('43 새 주차 입력 칸에 지난 주에 쓴 내용, 위에는 지난 주 미팅 요약', await pg.locator('.draft textarea.one').input_value() == '수정본: 홍보 일정 11/24로 변경' and '예시 품목 2 예시 메모 문장, 다음 주 다시 확인' in await pg.locator('.lastfb').inner_text() and '11월 4주' in await pg.locator('.lastfb').inner_text())
        await pg.locator('.tb', has_text='가팀').click(); await w()
        ck('43-1 확정하지 않은 요약(가팀)은 다음 주 입력 화면에 보이지 않음', await pg.locator('.lastfb').count() == 0)
        await pg.locator('.tb', has_text='나팀').click(); await w()
        ck('43-2 확정 피드백 중 안건 이름이 들어간 줄은 그 안건 위에 파란 상자로', await ev("okLines('나팀', '예시 품목 2').length") == 1 and await ev("okLines('나팀', '없는 제목').length") == 0 and await pg.locator('.okfb').count() == await ev("S.active.items.filter(i => i.team === '나팀' && okLines('나팀', i.title).length).length"), await ev("S.active.items.filter(i => i.team === '나팀').map(i => i.title)"))
        await pg.click('.top .tab[data-k=history]'); await w()
        c1 = pg.locator('.ht', has=pg.locator('.ht-h b', has_text='가팀')).first
        ck('44 히스토리 11월 4주: 팀 칸 오른쪽에 본부미팅 피드백이 자동으로 들어감', await pg.locator('.wk button').first.inner_text() != '' and '11월 4주' in await pg.locator('.wk button.on').inner_text() and '예시 품목 1 11월 목표 차이 해소 계획을 일자별로 정리해 다음 주 보고' in await c1.locator('.ht-fb').inner_text() and '본부미팅 피드백' in await c1.locator('.ht-fb').inner_text())
        box_ok = await ev("(() => { const c = [...document.querySelectorAll('.ht')].find(x => x.querySelector('.ht-h b').textContent === '가팀'); const l = c.querySelector('.ht-b > div').getBoundingClientRect(), r = c.querySelector('.ht-fb').getBoundingClientRect(); return r.left >= l.right - 1 && r.width >= 280 && Math.abs(r.top - l.top) < 2; })()")
        ck('45 피드백 칸은 내용 오른쪽에 나란히 놓임', box_ok)
        c2 = pg.locator('.ht', has=pg.locator('.ht-h b', has_text='라팀')).first
        ck('46 피드백이 없는 팀은 기록 없음, 지운 요약(다팀)은 들어가지 않음, 따로 넣은 문장(마팀)은 들어감', '기록 없음' in await c2.locator('.ht-fb').inner_text() and '기록 없음' in await pg.locator('.ht', has=pg.locator('.ht-h b', has_text='다팀')).first.locator('.ht-fb').inner_text() and '마팀 자료는 잘 봤습니다' in await pg.locator('.ht', has=pg.locator('.ht-h b', has_text='마팀')).first.locator('.ht-fb').inner_text())
        await audit('히스토리(주차별)')
        hv = await ev("(() => { const a = [...document.querySelectorAll('.hv')]; return {n:a.length, cut:a.filter(e => e.scrollHeight > e.clientHeight + 1 || getComputedStyle(e).overflow === 'hidden').length}; })()")
        ck('47 히스토리 칸은 잘리지 않음', hv['n'] >= 15 and hv['cut'] == 0, hv)
        await pg.click('[data-act=hw][data-w="11월 1주"]'); await w()   # 예시 데이터에서 피드백 기록이 없는 주차
        ck('48 요약 기록이 없던 옛 주차는 피드백 칸 없이 넓게', await pg.locator('.ht-fb').count() == 0 and await pg.locator('.hv').count() > 5)
        # 예시 데이터에서 지난 주차 피드백이 있는 팀은 가팀(11월 3주)과 다팀(11월 2주)뿐이라 가팀으로 확인한다
        await pg.click('[data-act=hmode][data-m=team]'); await pg.click('[data-act=hT][data-t="가팀"]'); await w()
        wk = await pg.locator('.ht .ht-h b').all_inner_texts()
        ck('49 팀별 보기: 가팀의 주차 흐름과 주차별 피드백이 이어짐', wk == ['11월 4주', '11월 3주', '11월 2주', '11월 1주'] and '예시 품목 1 11월 목표 차이' in await pg.locator('.ht').nth(0).locator('.ht-fb').inner_text() and '남은 기간 계획을 일자별로 정리해 다음 주에 보고 (예시)' in await pg.locator('.ht').nth(1).locator('.ht-fb').inner_text() and '기록 없음' in await pg.locator('.ht').nth(2).locator('.ht-fb').inner_text() and await pg.locator('.ht').nth(3).locator('.ht-fb').count() == 0, wk)
        await audit('히스토리(팀별)')
        await pg.click('[data-act=key][data-k="예시 품목 1"]'); await w()
        ck('50 검색', await pg.locator('.hit').count() == 32, await pg.locator('.hit').count())   # 예시 품목 1, 10~18의 KPI 칸: 주차마다 10팀 중 미제출 2팀을 빼면 8칸, 4주치
        await pg.click('[data-act=key][data-k=""]'); await w()

        # ---- 설정 ----
        await pg.click('.top .tab[data-k=settings]'); await w()
        await pg.locator('[data-ch=ttime][data-i="1"]').fill('09:30'); await w()
        await pg.locator('[data-ch=ttime][data-i="3"]').fill('11:00'); await w(); bad = await pg.locator('.toast').inner_text()
        await pg.locator('.orgrow input[data-k=chk]').nth(1).fill('확인담당 2'); await w()
        await pg.click('.top .tab[data-k=now]'); await w()
        ck('51 설정에서 기입 마감을 금 09:30으로 바꾸면 단계와 마감 표시에 반영, 순서가 뒤바뀌는 시각은 거절', '금 09:30까지' in await pg.locator('.ph').nth(0).inner_text() and '입력 마감 11/27(금) 09:30' in await pg.locator('.flow-h').inner_text() and '순서가 맞지 않아' in bad and await ev('stT(3)') == '금 14:00')
        await pg.click('.top .tab[data-k=settings]'); await w(); await pg.set_input_files('#imp', path); await w(400)
        ck('53 백업 파일로 복원(11월 4주, 요약 포함)', await ev('S.active.label') == '11월 4주' and await ev('S.active.notes.length') == 4)   # 요약 3건 + 메모장 파일 1건

        # ---- 실제 시계 ----
        await pg.click('[data-act=reset]'); await w()
        await ev("window.__now = '2026-11-20T10:05:00'; S.set.clock = 'real'; beat();"); await w()
        ck('54 실제 시계: 금 10:05면 기입 마감, 2단계로 따라가고 시점 버튼 숨김', await ev('S.active.stage') == 1 and await ev('S.tab') == 'mtg' and await pg.locator('[data-act=prev]').count() == 0)
        await ph('in'); await pg.locator('.draft textarea.one').focus(); await pg.locator('.draft textarea.one').type(' 쓰는 중')
        await ev("window.__now = '2026-11-20T12:05:00'; beat();"); await w()
        still = await ev("document.activeElement && document.activeElement.dataset.in"); val = await pg.locator('.draft textarea.one').input_value(); tst = await pg.locator('.toast').inner_text()
        await pg.locator('.sheet h2').click(); await w(400)
        ck('55 글을 쓰는 중에 시점이 넘어가도 화면을 바꾸지 않고, 입력을 마치면 반영', still == 'detail' and '쓰는 중' in val and '입력을 마치면' in tst and await ev('S.active.stage') == 2 and await pg.locator('.ph.now .nm').inner_text() == '출력과 본부미팅', (still, tst))
        await ev("window.__now = '2026-11-23T08:10:00'; beat();"); await w(); s4 = await ev('S.active.stage')
        await ev("window.__now = '2026-11-24T09:05:00'; beat();"); await w()
        ck('56 실제 시계: 월 08:10 출력 시점, 화 09:05에 다음 주차가 열림', s4 == 4 and await ev('S.active.label') == '11월 5주' and await ev('S.tab') == 'in')
        await ev("window.__now = null; localStorage.clear()"); await pg.reload(); await w(500)

        # ---- 좁은 화면 ----
        await pg.set_viewport_size({'width':390,'height':800}); await w(300); over = {}
        for k in ['in','mtg']:
            await ph(k)
            if k == 'mtg': await pg.click('[data-act=trSample]'); await w()
            over[k] = await ev('document.documentElement.scrollWidth - window.innerWidth')
        for k in ['history','settings']:
            await pg.click(f'.top .tab[data-k={k}]'); await w(); over[k] = await ev('document.documentElement.scrollWidth - window.innerWidth')
        ck('57 휴대폰 폭(390px)에서 가로 넘침 없음', all(v <= 1 for v in over.values()), over)
        await pg.click('.top .tab[data-k=history]'); await w(); await pg.screenshot(path=str(ROOT / 'tests/mobile_hist.png'))
        ck('58 스크립트 오류 0건', not errs, errs)
        await b.close()
        print('\n== 시인성 점검 =='); tot = 0; allf = {}; mn = 99
        for k, v in audits.items():
            tot += v['n']; mn = min(mn, v['minFont']); print(f"{k}: 글자 요소 {v['n']}개, 최소 {v['minFont']}px, 미달 {len(v['fails'])}건")
            for f in v['fails']: allf[(f['cls'], f['color'])] = f
        for f in allf.values(): print('  미달:', f)
        print(f'\n결과: {sum(1 for r in R if r[1])}/{len(R)} 통과, 글자 요소 {tot}개 점검, 최소 글자 {mn}px, 명암비 미달 유형 {len(allf)}건')
        raise SystemExit(0 if R and all(v for _, v in R) and not allf else 1)   # 실패나 명암비 미달이 있으면 Actions가 멈추게
asyncio.run(main())
