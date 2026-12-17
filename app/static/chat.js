// 초대 정보는 서버에서 참여 권한을 확인한 화면에만 존재한다.
const room = document.querySelector('#chat')
const roster = document.querySelector('#private-roster')
const members = document.querySelector('#members')
const log = document.querySelector('#messages')
const compose = document.querySelector('#compose')
const input = compose.elements.content
const sendButton = compose.querySelector('button')
const notice = document.querySelector('#chat-status')
const retryChat = document.querySelector('#retry-chat')
const counter = document.querySelector('#length')
const limit = Number(counter.textContent.split('/')[1])
let cursor = null
let visible = false
let revoked = false
let reading = false
let sending = false
let timer
let previousMembers = null

function element(tag, text, className='') {
  const node = document.createElement(tag)
  node.textContent = text
  node.className = className
  return node
}

members.onclick = async event => {
  if (!event.target.classList.contains('copy')) return
  const field = event.target.previousElementSibling
  const result = roster.querySelector('#copy-result')
  try {
    await navigator.clipboard.writeText(field.value)
    result.textContent = '게임 닉네임을 복사했어요.'
  } catch {
    field.focus()
    field.select()
    result.textContent = '자동 복사에 실패했어요. 선택된 닉네임을 직접 복사하세요.'
  }
}

// 명단이 같으면 수동 복사 중인 선택 영역을 유지한다.
function refreshMembers(list) {
  const snapshot = JSON.stringify(list)
  if (previousMembers === snapshot) return
  previousMembers = snapshot
  members.replaceChildren()
  for (const m of list) {
    const row = element('div', '', 'member')
    const info = element('span','')
    info.append(element('b',m.leader ? '파티장' : '파티원'),
                ' '+[m.nickname,m.position,m.tier].filter(Boolean).join(' · '))
    row.append(info)
    if (m.game_nickname) {
      const invite = element('div','','invite')
      const field = document.createElement('input')
      field.readOnly = true
      field.setAttribute('aria-label','초대용 게임 닉네임')
      field.value = m.game_nickname + (m.tagline ? '#'+m.tagline : '')
      invite.append(field,element('button','복사','outline copy'))
      row.append(invite)
    } else {
      row.append(element('span','미등록'))
    }
    members.append(row)
  }
}

function display(items) {
  const atBottom = log.scrollHeight - log.clientHeight - log.scrollTop < 40
  for (const msg of items) {
    if (cursor !== null && msg.id <= cursor) continue
    // 사용자 입력은 HTML로 해석하지 않는다.
    if (msg.type === 'SYSTEM') {
      log.append(element('div',msg.content,'system'))
    } else {
      const bubble = element('div','',msg.mine ? 'message mine' : 'message')
      const author = (msg.leader ? '파티장 · ' : '') + msg.nickname
      bubble.append(element('header',author + '　' + msg.time),
                    element('p',msg.content))
      log.append(bubble)
    }
    cursor = msg.id
  }
  if (cursor === null) cursor = 0
  if (atBottom) log.scrollTop = log.scrollHeight
}

function lostAccess(response) {
  if (![401,403,404].includes(response.status)) return false
  if (!revoked) {
    revoked = true
    clearTimeout(timer)
    observer.disconnect()
    members.replaceChildren()
    previousMembers = null
    log.replaceChildren()
    roster.remove()
    room.replaceWith(element('section','파티가 종료되었거나 참여 권한이 없어 채팅과 초대 정보를 닫았습니다.'))
  }
  return true
}

// 한 번에 하나의 조회만 허용한다. 탭이나 채팅이 안 보이면 예약도 중단한다.
function active() {
  return !revoked && visible && !document.hidden && room.getClientRects().length > 0
}

async function poll() {
  clearTimeout(timer)
  if (!active() || reading) return
  reading = true
  try {
    const query = cursor === null ? '' : '?after='+cursor
    const response = await fetch(room.dataset.url+query,{cache:'no-store',signal:AbortSignal.timeout(10000)})
    if (lostAccess(response)) return
    if (!response.ok) throw Error()
    const data = await response.json()
    if (revoked) return
    refreshMembers(data.members)
    display(data.items)
    if (!retryChat.hidden) notice.textContent = ''
    retryChat.hidden = true
  } catch {
    notice.textContent = '채팅을 불러오지 못했어요. 다시 시도하세요.'
    retryChat.hidden = false
  } finally {
    reading = false
    if (active()) timer = setTimeout(poll,3000)
  }
}

const observer = new IntersectionObserver(entries => {
  visible = entries[0].isIntersecting
  poll()
})
observer.observe(room)
document.addEventListener('visibilitychange',poll)
window.addEventListener('pageshow',event => {
  if (event.persisted) location.reload()
})
retryChat.onclick = poll

function countText() {
  const chars = Array.from(input.value)
  if (chars.length > limit) input.value = chars.slice(0,limit).join('')
  counter.textContent = Math.min(chars.length,limit)+'/'+limit
  sendButton.disabled = sending || !input.value.trim()
}
input.oninput = countText
countText()

compose.onsubmit = async event => {
  event.preventDefault()
  if (sending || revoked || !input.value.trim()) return
  const original = input.value
  sending = true
  countText()
  try {
    const response = await fetch(room.dataset.url,{
      method:'POST', body:new FormData(compose),signal:AbortSignal.timeout(10000)
    })
    if (lostAccess(response)) return
    const data = await response.json()
    if (!response.ok) {
      notice.textContent = data.error || '전송에 실패했어요.'
      return
    }
    if (input.value === original) input.value = ''
    notice.textContent = ''
    await poll()
  } catch {
    notice.textContent = '전송 결과를 확인할 수 없어요. 대화를 확인한 후 다시 전송하세요.'
  } finally {
    sending = false
    countText()
  }
}
