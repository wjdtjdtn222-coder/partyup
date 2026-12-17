const select = s => document.querySelector(s)
const rules = JSON.parse(select('#rules')?.textContent || '{}')

document.addEventListener('submit', event => {
  const question = event.submitter?.dataset.confirm
  if (question && !confirm(question)) event.preventDefault()
})

// 서버에서 전달받은 조건으로 생성·수정 양식을 구성한다.
const editor = select('#editor')
if (editor) {
  const fields = editor.elements
  function options(key, entries, initial) {
    const field = fields[key]
    field.replaceChildren(...entries.map(([value, label]) => new Option(label, value)))
    if (entries.some(([value]) => String(value) === initial)) field.value = initial
  }
  function refresh(first, gameChanged) {
    const game = rules.games[fields.game.value]
    const notice = select('#register-game')
    if (notice) {
      const registered = JSON.parse(notice.dataset.games).includes(fields.game.value)
      notice.hidden = registered
      notice.querySelector('a').href = '/me#account-' + fields.game.value
      editor.querySelector('button').disabled = !registered
    }
    if (gameChanged) {
      options('mode', Object.entries(game.modes).map(([k,v]) => [k,v[0]]),
              first && fields.mode.dataset.value)
    }
    const mode = fields.mode.value
    const maximum = game.modes[mode][1]
    const hidden = rules.hidden.includes(mode)
    const lists = {
      capacity: Array.from({length:maximum-1}, (_,i) => maximum-i),
      position: hidden ? [] : game.roles,
      pubg_match: game.matches || [],
      perspective: game.views || []
    }
    for (const [key, values] of Object.entries(lists)) {
      fields[key].parentElement.hidden = !values.length
      options(key, values.map(v => [v,v]), first && fields[key].dataset.value)
    }
    fields.tier.parentElement.hidden = hidden
  }
  options('game', Object.entries(rules.games).map(([k,v]) => [k,v.name]), fields.game.dataset.value)
  refresh(true,true)
  fields.game.onchange = () => refresh(false,true)
  fields.mode.onchange = () => refresh(false,false)
}

const board = select('#board')
if (board) {
  const form = select('#search')
  const fields = form.elements
  const progress = select('#progress')
  let sequence = 0
  function sync(url) {
    const params = url.searchParams
    for (const key of ['game','mode','q']) fields[key].value = params.get(key) || ''
    fields.open_only.checked = params.get('open_only') === '1'
    for (const group of board.querySelectorAll('[data-for]')) {
      group.hidden = group.dataset.for !== fields.game.value
    }
    for (const key of ['game','mode']) {
      for (const link of board.querySelectorAll('[data-'+key+']')) {
        link.classList.toggle('active', link.dataset[key] === fields[key].value)
        const target = new URL(url)
        target.searchParams.delete('page')
        if (key === 'game') target.searchParams.delete('mode')
        target.searchParams.set(key, link.dataset[key])
        link.href = target
      }
    }
  }
  function draw(data,url) {
    select('#count').textContent = '모집글 '+data.total+'개'
    const body = select('tbody')
    body.replaceChildren()
    for (const p of data.items) {
      const row = body.insertRow()
      const status = row.insertCell()
      status.textContent = rules.labels[p.status]
      status.className = p.status
      const game = rules.games[p.game]
      const name = document.createElement('span')
      name.className = 'game-name'
      name.textContent = game.name
      const mode = document.createElement('span')
      mode.className = 'game-mode'
      mode.textContent = game.modes[p.mode][0]
      row.insertCell().append(name, mode)
      const link = document.createElement('a')
      link.href = '/parties/'+p.id
      link.textContent = p.title
      row.insertCell().append(link)
      for (const value of [p.mic,p.leader,p.members+'/'+p.capacity+'명']) row.insertCell().textContent = value
    }
    select('#empty').hidden = !!data.items.length
    const pages = select('#pages')
    pages.replaceChildren()
    if (!data.items.length) return
    const last = Math.ceil(data.total/data.page_size)
    function page(number,label) {
      const a = document.createElement('a')
      const target = new URL(url)
      target.searchParams.set('page',number)
      if (number>=1 && number<=last) a.href = target
      a.textContent = label
      if (number===data.page) a.className = 'active'
      pages.append(a)
    }
    page(data.page-1,'‹')
    for (let i=Math.max(1,data.page-2);i<=Math.min(last,data.page+2);i++) page(i,i)
    page(data.page+1,'›')
  }
  // 조회 실패와 정상적인 검색 결과 0건을 구분한다.
  function showResults(visible) {
    for (const area of board.querySelectorAll('#count, .scroll, #pages')) {
      area.hidden = !visible
    }
    if (!visible) select('#empty').hidden = true
  }
  async function load(url,push=true) {
    const ticket = ++sequence
    if (push) history.pushState(null,'',url)
    sync(url)
    progress.hidden = false
    progress.textContent = '불러오는 중…'
    try {
      const response = await fetch('/api/parties'+url.search)
      if (!response.ok) throw Error()
      const data = await response.json()
      // 늦게 끝난 이전 요청은 최신 화면을 바꾸지 않는다.
      if (ticket !== sequence) return
      draw(data,url)
      showResults(true)
      progress.hidden = true
    } catch {
      if (ticket !== sequence) return
      showResults(false)
      progress.textContent = '목록을 불러오지 못했어요. '
      const retry = document.createElement('button')
      retry.textContent = '재시도'
      retry.onclick = () => load(url,false)
      progress.append(retry)
    }
  }
  board.onclick = event => {
    const a = event.target.closest('a[href]')
    if (!a || a.closest('tbody') || event.ctrlKey || event.metaKey) return
    event.preventDefault()
    load(new URL(a.href))
  }
  form.onsubmit = event => {
    event.preventDefault()
    load(new URL('/?'+new URLSearchParams(new FormData(form)),location.origin))
  }
  fields.open_only.onchange = () => form.requestSubmit()
  window.onpopstate = () => load(new URL(location.href),false)
}
