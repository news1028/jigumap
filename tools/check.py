"""사이트 화면 자동 점검 (빌드 뒤, 커밋 전에 실행)
   python3 tools/check.py  → 폰 크기(390px)로 index.html을 열어 핵심 칸이 비었는지, 스크립트 오류가 있는지 본다.
   결과: 마지막 줄에 '화면 점검 통과' 또는 '화면 점검 실패: …'. 종료 코드 0=통과, 1=실패, 3=점검 도구 없음.
   사진: /tmp/jigumap_check_*.png (예약 실행이 직접 Read로 볼 수 있다)
   실패해도 사이트 올리기를 막지는 않는다. 실패 내용을 운영기록2 '저장·사이트·금지어' 칸과 메시지에 적는다."""
import asyncio, os, sys
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
try:
    from playwright.async_api import async_playwright
except Exception:
    print('화면 점검 못 함: playwright 없음 (pip install playwright --break-system-packages && python3 -m playwright install chromium)')
    sys.exit(3)

async def main():
    bad = []
    async with async_playwright() as p:
        try:
            b = await p.chromium.launch()
        except Exception as e:
            print('화면 점검 못 함: 브라우저 실행 실패', str(e).splitlines()[0][:120]); sys.exit(3)
        pg = await b.new_page(viewport={'width': 390, 'height': 844}, device_scale_factor=2)
        errs = []
        pg.on('pageerror', lambda e: errs.append(str(e).splitlines()[0][:150]))
        # 바깥 글꼴·CDN 요청은 막는다(예약 실행 환경에서 프록시 403으로 시간 초과가 나던 원인)
        await pg.route('**/*', lambda rt: rt.continue_() if rt.request.url.startswith(('file:', 'data:', 'blob:')) else rt.abort())
        await pg.goto('file://' + os.path.join(R, 'index.html'))
        await pg.wait_for_timeout(1500)
        for btn in await pg.query_selector_all('button:has-text("닫기")'):
            if await btn.is_visible():
                await btn.click()
        await pg.wait_for_timeout(600)
        js = """() => {
          const q=s=>document.querySelector(s), h=e=>e?e.getBoundingClientRect().height:0;
          const news=q('#vNews');
          return {
            newsH: h(news),
            panels: news?news.querySelectorAll('.pn').length:0,
            raw: news?news.querySelectorAll('.pn.raw').length:0,
            dd: h(q('.ddlive')),
            ddItems: document.querySelectorAll('.ddlive .dday > *').length,
            pipes: news?(news.innerText.match(/\\|\\s*---/g)||[]).length:0,
            wide: [...document.querySelectorAll('#vNews table')].filter(t=>t.getBoundingClientRect().width>420).length,
            sc: document.querySelectorAll('.rxsc > li, .scl .sc').length,
            code: news?(news.innerText.match(/\\[native code\\]|function \\w+\\(\\)|undefined|\\[object Object\\]/g)||[]).length:0,
            qmark: news?(news.innerText.match(/입력 \\?|통과 \\?/g)||[]).length:0
          }}"""
        r = await pg.evaluate(js)
        await pg.screenshot(path='/tmp/jigumap_check_news.png')
        if r['newsH'] < 800 or r['panels'] < 4: bad.append(f"뉴스 탭이 거의 비었음(칸 {r['panels']}개)")
        if r['raw'] < 2: bad.append(f"원문 칸이 {r['raw']}개뿐")
        if r['dd'] < 60: bad.append(f"상황판 높이 {int(r['dd'])}px(사라졌을 수 있음)")
        if r['pipes']: bad.append(f"표가 글자 그대로 보임 {r['pipes']}곳")
        if r['wide']: bad.append(f"폰 폭을 넘는 표 {r['wide']}개")
        if r['sc'] == 0: bad.append('시나리오 카드 0개')
        if r['code']: bad.append(f"글 대신 코드 조각이 보임 {r['code']}곳(day.json 칸 모양 확인)")
        if r['qmark']: bad.append(f"통합 라인 숫자가 '?'로 보임 {r['qmark']}곳")
        # 오후판 (있을 때만)
        pm = await pg.query_selector('button:has-text("오후판")')
        if pm and await pm.is_visible() and await pm.is_enabled():  # 오후판이 아직 없으면 버튼이 꺼져 있음
            await pm.click(); await pg.wait_for_timeout(800)
            ph = await pg.evaluate("()=>{const v=document.querySelector('#pmV');return v?v.getBoundingClientRect().height:0}")
            await pg.screenshot(path='/tmp/jigumap_check_pm.png')
            if ph < 400: bad.append(f'오후판 칸 높이 {int(ph)}px')
        # 기록실
        arc = await pg.query_selector('button[data-v=arc]')
        if arc:
            await arc.click(); await pg.wait_for_timeout(800)
            a = await pg.evaluate("""()=>({kpi:document.querySelectorAll('#aKpi .kp').length,
                ko:document.querySelectorAll('#aK2 rect').length, sc:document.querySelectorAll('#aS2 svg').length,
                ru:document.querySelectorAll('#aM2 .mr').length, last:(document.querySelector('#aM2 .mn')||{}).textContent||''})""")
            await pg.screenshot(path='/tmp/jigumap_check_arc.png')
            if a['kpi'] < 5 or a['ko'] == 0 or a['sc'] == 0 or a['ru'] == 0:
                bad.append(f"기록실 그래프 빠짐({a})")
            print('기록실 최신 실행 줄:', a['last'])
        await b.close()
    if errs: bad.append('스크립트 오류 ' + str(len(errs)) + '개: ' + errs[0])
    print('측정:', r)
    print('화면 점검 통과' if not bad else '화면 점검 실패: ' + ' / '.join(bad))
    sys.exit(0 if not bad else 1)

asyncio.run(main())
