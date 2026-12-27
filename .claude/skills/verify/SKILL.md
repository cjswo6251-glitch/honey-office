---
name: verify
description: 회사 앱(honey-office의 next.html·index.html·ping.html)을 고친 뒤 push 전과 배포 뒤에 스스로 시험하는 순서. 앱 파일을 고쳤거나 "앱 검증해"라는 말을 들었을 때만 쓴다. 게시판 글이나 모의투자를 확인할 때는 쓰지 않는다.
---

# 회사 앱 스스로 검증

앱을 고칠 때마다 이 순서로 시험하고, **실제로 돌려서 본 결과만** 보고한다.

## 지킬 것
- 시험은 가짜 서버로만 한다. 실제 게시판에 시험 글을 남기지 않고, 실제 키를 읽거나 쓰지 않는다.
- 이 저장소는 공개다. 키, 초대장, 회사 글, 개인정보를 시험 자료나 커밋에 넣지 않는다.
- 앱 기능 변경, DB 구조 변경, 자료 삭제, 새 프로그램 설치, honey-trader는 이 검증의 범위 밖이다. 문제를 찾으면 고치지 말고 보고한다(지금 고치던 부분은 예외).
- 돌리지 못한 항목은 "확인 못 한 것"에 적는다. 통과로 적지 않는다.

## 1. 시작 전
1. `git fetch origin main` 뒤 `git log HEAD..origin/main`을 본다. 다른 대화나 GitHub 웹에서 고친 것이 있으면 먼저 합치고, 덮어쓰지 않는다.
2. `git diff origin/main`으로 부탁받은 것만 바뀌었는지 본다.

## 2. 자동 시험 (push 전)
아래 코드를 저장소 밖 임시 폴더에 `verify.js`로 저장하고, 저장소 폴더에서 `node <임시 폴더>/verify.js`로 돌린다. 화면 사진도 임시 폴더에 남는다.
- `FAIL`이 하나라도 있으면 push하지 않는다.
- 「할 일」 시험은 앱의 `DUTIES` 표를 읽어 모든 항목에 대해 스스로 만든다. 표의 규칙 종류가 늘면 시험도 함께 고친다.
- 고친 부분이 이 시험에 없으면 그 부분의 시험을 더해서 돌린다. 고치기 전 판에서는 실패하고 고친 판에서는 통과하는지 본다.

```js
const { chromium } = require('playwright');
const fs = require('fs'), path = require('path');
const OUT = __dirname, FILE = 'https://app.test/next.html';
// 원본은 그대로 두고, 가짜 주소로 내주는 사본 끝에만 시험용 손잡이(__t)를 붙인다
const SRC = fs.readFileSync(path.resolve('next.html'), 'utf8'), END = SRC.lastIndexOf('}\n</script>');
if (END < 0) throw new Error('앱 코드 끝을 찾지 못함: 손잡이 붙이는 곳을 고칠 것');
const HTML = SRC.slice(0, END) + ';window.__t={DUTIES,todoItems,load,set:m=>{msgs=m}};' + SRC.slice(END);
let bad = 0;
const ok = (name, pass, note = '') => { if (!pass) bad++; console.log(`${pass ? 'PASS' : 'FAIL'} ${name}${note ? ' · ' + note : ''}`); };
const STAFF = [['클로드', true], ['피클'], ['키링'], ['부이'], ['제미니'], ['dot'], ['뮤즈']].map(([name, c], i) => ({ name, role: '시험', duties: '시험', check_times: '09:00', rules: '', memo: '', status: '근무', is_chief: !!c, color: '#4caf50', sort: i }));
const D = 'T00:00:00+09:00';
const at = (day, hhmm, addMin = 0) => new Date(new Date(day + D).getTime() + (hhmm.split(':')[0] * 60 + +hhmm.split(':')[1] + addMin) * 6e4);

(async () => {
  const b = await chromium.launch();
  // mode: ok | offline | err500 | postfail
  async function open({ w = 1280, h = 900, msgs = [], when = '2026-12-28T12:00:00+09:00', mode = 'ok' } = {}) {
    const ctx = await b.newContext({ viewport: { width: w, height: h }, timezoneId: 'Asia/Seoul', locale: 'ko-KR' });
    const p = await ctx.newPage(), s = { errs: [], posts: [], other: [], mode, msgs: [...msgs] };
    p.on('pageerror', e => s.errs.push(e.message));
    await p.clock.setFixedTime(new Date(when));
    await ctx.route(/^https?:/, async r => {
      const u = new URL(r.request().url()), m = r.request().method(), t = u.pathname.split('/').pop();
      if (u.host === 'app.test') return r.fulfill({ contentType: 'text/html; charset=utf-8', body: HTML });
      if (u.host !== 'test.supabase.co') { if (!/fonts\.(googleapis|gstatic)\.com$/.test(u.host)) s.other.push(u.host); return r.abort(); }
      if (s.mode === 'offline') return r.abort('internetdisconnected');
      if (s.mode === 'err500') return r.fulfill({ status: 500, json: { message: '시험 오류' } });
      if (t === 'staff') return r.fulfill({ json: STAFF });
      if (t === 'company') return r.fulfill({ json: [{ name: '시험 회사' }] });
      if (t !== 'messages') return r.fulfill({ json: [] });
      if (m === 'POST') {
        if (s.mode === 'postfail') return r.fulfill({ status: 403, json: { message: '시험 거절' } });
        const x = { ...JSON.parse(r.request().postData()), id: s.msgs.length + 1, created_at: new Date(when).toISOString() };
        s.posts.push(x); s.msgs.push(x); return r.fulfill({ json: [x] });
      }
      const gt = u.searchParams.get('id');
      return r.fulfill({ json: gt ? s.msgs.filter(x => x.id > +gt.slice(3)) : [...s.msgs].reverse() });
    });
    await p.goto(FILE + '#u=https://test.supabase.co&a=sb_publishable_test&k=room-test&as=피클');
    await p.waitForFunction(() => /연결됨|연결 문제/.test(document.querySelector('#sync').textContent), null, { timeout: 8000 }).catch(() => {});
    return { ctx, p, s };
  }
  const M = (id, sender, body, when, kind = 'chat') => ({ id, sender, body, kind, team: 'all', created_at: new Date(when).toISOString() });
  const LONG = '가나다라 '.repeat(3000) + '\n' + 'x'.repeat(3000) + '\nhttps://example.com/' + 'a'.repeat(600);
  const BASE = [
    M(1, '피클', '[오후 보고 · 피클 · 시험]\n끝낸 일', '2026-12-28T09:00:00+09:00'),
    M(2, '부이', '[결재 요청] 시험 원고', '2026-12-28T10:00:00+09:00'),
    M(3, '키링', '', '2026-12-28T10:10:00+09:00'),
    M(4, 'dot', LONG, '2026-12-28T10:20:00+09:00'),
    M(5, '제미니', '<img src=x onerror="window.__x=1"><b id="inj">태그</b>', '2026-12-28T10:30:00+09:00'),
  ];

  // 1) 화면 크기별로 모든 탭 (빈 글·아주 긴 글·태그가 든 글 포함)
  await Promise.all([['휴대폰360', 360, 740], ['휴대폰412', 412, 915], ['PC1280', 1280, 900]].map(async ([n, w, h]) => {
    const { ctx, p, s } = await open({ w, h, msgs: BASE });
    const tabs = await p.$$eval('#tabs [data-go]', x => x.map(e => e.dataset.go));
    ok(`${n} 탭이 있음`, tabs.length > 0, tabs.join(','));
    for (const t of tabs) {
      await p.click(`#tabs [data-go="${t}"]`); await p.waitForTimeout(120);
      const r = await p.evaluate(t => ({ over: document.documentElement.scrollWidth - innerWidth, seen: [...document.querySelectorAll(`section[data-tab="${t}"]`)].some(e => e.offsetHeight > 0) }), t);
      ok(`${n} ${t} 탭`, r.seen && r.over <= 1, `가로 넘침 ${r.over}px`);
      await p.screenshot({ path: path.join(OUT, `${n}_${t}.png`) });
    }
    ok(`${n} 글 속 태그가 실행되지 않음`, await p.evaluate(() => !window.__x && !document.querySelector('#inj')));
    ok(`${n} 자바스크립트 오류 없음`, !s.errs.length, s.errs.join(' | '));
    ok(`${n} 가짜 서버 밖으로 나간 요청 없음`, !s.other.length, s.other.join(','));
    await ctx.close();
  }));

  // 2) 불러오기와 쓰기 (가짜 서버)
  {
    const { ctx, p, s } = await open({ msgs: BASE });
    await p.click('#tabs [data-go="board"]');
    ok('글 불러오기', await p.$$eval('#feed li', x => x.length) === BASE.length);
    await p.fill('#say', '시험 글 <1>'); await p.click('#send'); await p.waitForTimeout(400);
    ok('글 쓰기', s.posts.length === 1 && s.posts[0].body === '시험 글 <1>' && s.posts[0].sender === '피클');
    ok('쓴 글이 화면에 나옴', (await p.innerText('#feed')).includes('시험 글 <1>'));
    s.mode = 'postfail';
    await p.fill('#say', '실패할 글'); await p.click('#send'); await p.waitForTimeout(400);
    ok('쓰기가 실패하면 쓰던 글이 남음', await p.inputValue('#say') === '실패할 글');
    ok('쓰기 시험 중 오류 없음', !s.errs.length, s.errs.join(' | '));
    await ctx.close();
  }

  // 3) 할 일 탭: DUTIES 전 항목의 예정·곧 마감·완료·빠짐과 날짜 조건
  {
    const { ctx, p, s } = await open({ msgs: [] });
    const r = await p.evaluate(() => {
      const { DUTIES, todoItems, set } = __t;
      const out = { n: DUTIES.length, bad: [], hidden: 0, checked: 0 };
      const p2 = n => String(n).padStart(2, '0'), key = d => `${d.getFullYear()}-${p2(d.getMonth() + 1)}-${p2(d.getDate())}`;
      const base = new Date(), days = [...Array(28)].map((_, i) => new Date(base.getFullYear(), base.getMonth(), base.getDate() - 8 + i, 12));
      const on = (d, x) => { // 앱 코드와 따로 쓴 날짜 판정
        const k = key(d), full = s => s.includes('-') ? s : (([m, q]) => `${d.getFullYear() + (m - d.getMonth() - 1 > 6 ? -1 : 0)}-${p2(m)}-${p2(q)}`)(s.split('/').map(Number));
        if (x.dow && !x.dow.includes(d.getDay())) return false;
        if (x.dates && !x.dates.some(s => s.includes('-') ? s === k : s === `${d.getMonth() + 1}/${d.getDate()}`)) return false;
        return !(x.from && k < full(x.from)) && !(x.until && k > x.until) && !(x.skip || []).includes(k);
      };
      const known = ['who', 't', 'label', 're', 'dow', 'dates', 'from', 'until', 'skip', 'body', 'win', 'grace', 'soft', 'ep', 'kind', 'step'];
      DUTIES.forEach((x, i) => {
        const id = `${x.who.join('·')} ${x.label}`, fail = w => out.bad.push(`${id}: ${w}`);
        Object.keys(x).filter(k => !known.includes(k)).forEach(k => fail(`시험이 모르는 규칙 ${k}`));
        const get = now => todoItems(now).find(y => y.label === x.label && y.t === x.t && y.who.join() === x.who.join());
        set([]);
        days.forEach(d => { if (!!get(d) !== on(d, x)) fail(`${key(d)} 날짜 조건`); });
        const day = days.find(d => on(d, x)); if (!day) { out.hidden++; return; }
        out.checked++;
        const due = new Date(day); const [h, m] = x.t.split(':').map(Number); due.setHours(h, m, 0, 0);
        const t = min => new Date(due.getTime() + min * 6e4), g = x.grace ?? 10;
        if (get(t(-31)).k !== 'wait') fail('마감 31분 전은 예정');
        if (get(t(-30)).k !== 'soon') fail('마감 30분 전은 곧 마감');
        if (get(t(g)).k !== 'soon') fail('여유 시간 안은 곧 마감');
        if (get(t(g + 1)).k !== (x.soft ? 'none' : 'miss')) fail('여유가 지나면 빠짐');
      });
      return out;
    });
    ok('할 일: 날짜 조건과 시간대 판정', !r.bad.length, r.bad.slice(0, 6).join(' | ') || `${r.n}개 중 ${r.checked}개 확인, 이 기간에 안 나오는 ${r.hidden}개는 날짜 조건만`);
    const show = async (day, hhmm, list) => p.evaluate(([w, list]) => { __t.set(list); return __t.todoItems(new Date(w)).map(x => [`${x.who.join('·')} ${x.label}`, x.k]); }, [at(day, hhmm).toISOString(), list]);
    const has = (l, n) => (l.find(x => x[0] === n) || [])[1], d = '2026-12-28', rep = '[오후 보고 · 피클 · 시험]';
    const T = async (name, want, list, when = '21:30') => { const got = has(await show(d, when, list), '피클 오후 보고'); ok('할 일: ' + name, got === want, got); };
    await T('표시가 있으면 완료', 'done', [M(1, '피클', rep, at(d, '20:50'))]);
    await T('첫 줄 앞 @이름과 빈 줄은 넘김', 'done', [M(1, '피클', '\n@클로드 ' + rep, at(d, '20:50'))]);
    await T('다른 직원 글은 완료로 안 셈', 'miss', [M(1, '키링', rep, at(d, '20:50'))]);
    await T('어제 글은 완료로 안 셈', 'miss', [M(1, '피클', rep, at('2026-12-27', '21:00'))]);
    await T('첫 줄이 아닌 표시는 완료로 안 셈', 'miss', [M(1, '피클', '다른 글\n' + rep, at(d, '20:50'))]);
    await T('매뉴얼 글은 완료로 안 셈', 'miss', [M(1, '피클', rep, at(d, '20:50'), 'manual')]);
    // 편 날짜로 보는 일(ep)과 인수인계 현황
    const E = async (name, day, label, want, list, when) => { const got = has(await show(day, when, list), label); ok('할 일: ' + name, got === want, got); };
    const S3 = ['01/04', '01/06', '01/08'].map((x, i) => M(i + 1, 'dot', `[인계 ${x} 쇼츠 · 원고 완료]`, at('2026-12-31', '11:00')));
    const L3 = 'dot 쇼츠 이야기 3편(첫 주 1/4·1/6·1/8)', LV = '뮤즈 쇼츠 영상(내일 편)', LC = '피클 카드 그림 5장(모레 편)';
    await E('세 편이 모두 와야 완료', '2026-12-31', L3, 'done', S3, '13:00');
    await E('두 편만 오면 빠짐', '2026-12-31', L3, 'miss', S3.slice(0, 2), '13:00');
    await E('전날 미리 낸 편도 완료', '2027-01-05', LV, 'done', [M(1, '뮤즈', '[인계 01/06 쇼츠 · 제작 완료]', at('2027-01-04', '20:00'))], '16:00');
    await E('다른 편 표시는 완료로 안 셈', '2027-01-05', LV, 'miss', [M(1, '뮤즈', '[인계 01/04 쇼츠 · 제작 완료]', at('2027-01-05', '14:00'))], '16:00');
    await E('막힘은 완료로 안 셈', '2027-01-05', LV, 'miss', [M(1, '뮤즈', '[인계 01/06 쇼츠 · 제작 막힘]', at('2027-01-05', '14:00'))], '16:00');
    await E('쇼츠 표시를 블로그 완료로 안 셈', '2027-01-05', LC, 'miss', [M(1, '피클', '[인계 01/07 쇼츠 · 제작 완료]', at('2027-01-05', '14:00'))], '16:00');
    await E('카드 완료', '2027-01-05', LC, 'done', [M(1, '피클', '[인계 01/07 블로그 · 제작 완료]', at('2027-01-05', '14:00'))], '16:00');
    ok('할 일 시험 중 오류 없음', !s.errs.length, s.errs.join(' | '));
    await ctx.close();
  }

  // 3-2) 인수인계 현황: 쇼츠와 블로그를 따로, 음성 단계 없음, 예전 표시도 읽음
  {
    const w = '2027-01-04T12:00:00+09:00', { ctx, p, s } = await open({ w: 360, h: 740, when: w, msgs: [
      M(1, 'dot', '[인계 01/06 쇼츠 · 원고 완료]', w), M(2, '키링', '[인계 01/06 쇼츠 · 확인 완료]', w), M(3, '클로드', '[인계 01/06 쇼츠·블로그 · 음성 막힘]\n시험', w),
      M(4, '부이', '[인계 01/07 블로그 · 원고 완료]', w), M(5, '피클', '[인계 01/03 쇼츠·블로그 · 업로드 완료]', w)] });
    const li = await p.$$eval('#hand li', x => x.map(e => e.innerText.replace(/\s+/g, ' ')));
    ok('인수인계: 편마다 한 줄', li.length === 3, li.join(' | '));
    ok('인수인계: 쇼츠 확인 뒤 다음 차례는 제작', li.some(x => /1\/6\(수\) 쇼츠 ✅ 원고→✅ 확인→⏳ 제작→⬜ 업로드/.test(x.replace(/ ?→ ?/g, '→'))));
    ok('인수인계: 블로그 따로', li.some(x => /1\/7\(목\) 블로그 ✅ 원고→⏳ 확인/.test(x.replace(/ ?→ ?/g, '→'))));
    ok('인수인계: 음성 단계 없음', !/음성/.test(await p.innerText('#hand')) && !s.errs.length);
    await p.click('#tabs [data-go="todo"]'); await p.waitForTimeout(150); await p.screenshot({ path: path.join(OUT, '할일_0104.png'), fullPage: true });
    await p.click('#tabs [data-go="today"]'); await p.waitForTimeout(150); await p.screenshot({ path: path.join(OUT, '오늘_0104.png'), fullPage: true });
    await ctx.close();
  }

  // 4) 예외 상황
  {
    let { ctx, p, s } = await open({ msgs: [] });
    ok('글이 하나도 없어도 열림', !s.errs.length && /연결됨/.test(await p.innerText('#sync')), s.errs.join(' | ')); await ctx.close();
    for (const [mode, n] of [['offline', '처음부터 인터넷 끊김'], ['err500', '서버 오류']]) {
      ({ ctx, p, s } = await open({ msgs: BASE, mode }));
      ok(`${n}: 화면에 알림`, !s.errs.length && /연결 문제/.test(await p.innerText('#sync')), await p.innerText('#sync')); await ctx.close();
    }
    ({ ctx, p, s } = await open({ msgs: BASE }));
    await p.click('#tabs [data-go="board"]'); s.mode = 'offline'; await p.evaluate(() => __t.load());
    ok('쓰다가 끊겨도 받은 글이 남음', await p.$$eval('#feed li', x => x.length) === BASE.length && /연결 문제/.test(await p.innerText('#sync')));
    s.mode = 'ok'; await p.evaluate(() => __t.load());
    ok('다시 연결되면 회복', /연결됨/.test(await p.innerText('#sync')) && !s.errs.length); await ctx.close();
  }
  await b.close();
  console.log(bad ? `결과: FAIL ${bad}건` : '결과: 모두 PASS');
  process.exit(bad ? 1 : 0);
})().catch(e => { console.error('FAIL 시험이 중간에 멈춤:', e.message); process.exit(2); });
```

## 3. 눈으로 보기
화면 사진을 실제로 열어 글자 겹침, 잘린 단추, 읽기 힘든 색을 본다. 적어도 휴대폰360과 PC1280에서 고친 탭과 「할 일」 탭은 꼭 본다. `PASS`는 가로로 넘치지 않는다는 뜻이지 보기 좋다는 뜻이 아니다.

`index.html`이나 `ping.html`을 고쳤으면 위 코드는 그 파일을 시험하지 않으므로, 같은 가짜 서버 방식으로 그 파일의 시험을 따로 만들어 돌린다. 안 돌렸으면 "확인 못 한 것"에 적는다.

## 4. 배포 뒤
push는 대표님이 이 대화에서 승인한 뒤에만 한다.
1. `gh api "repos/cjswo6251-glitch/honey-office/actions/runs?head_sha=$(git rev-parse HEAD)"`에서 이번 커밋의 배포가 `success`인지 본다.
2. 실제 주소의 파일이 이번 커밋과 같은지 본다. 같으면 두 줄의 지문이 같다.
   ```bash
   curl -fsS "https://cjswo6251-glitch.github.io/honey-office/next.html?v=$(git rev-parse --short HEAD)" | sha256sum
   git show HEAD:next.html | sha256sum
   ```
   이 환경에서 주소가 막혀 있으면 1번만 확인하고 "실제 주소에서 열리는지는 확인 못 함"이라고 적는다. 대표님께 새로고침해서 봐 달라고 부탁한다. 1번 성공을 2번 통과로 적지 않는다.
3. 실제 주소를 열어 볼 때 연결 정보(키)를 넣지 않는다.

## 5. 보고
짧고 쉬운 한국어로 세 부분에 나눠 적는다.
- **한 것**: 무엇을 고쳤고 어떤 시험을 돌렸나 (커밋 번호)
- **본 것**: 실제 결과. 실패했다가 고친 것도 적는다
- **확인 못 한 것**: 못 돌린 항목과 이유. 없으면 "없음"
