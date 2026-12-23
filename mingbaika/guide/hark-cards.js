/* Page behavior for Hark's photo cards: photos to swipe or tap through, photos that fail to load taken out, and a sheet that opens a tile's whole card. style-gates: data */
;(function () {
  'use strict'

  var reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)')

  // A card with one photo stays still; with several, the reader swipes between them, and a tap,
  // Enter or Space shows the next one. The dots follow whichever photo is in view.
  function wire(photos) {
    var shots = [].slice.call(photos.querySelectorAll('img'))
    if (shots.length < 2 || photos.hasAttribute('data-turn')) return
    var card = photos.closest('.photo-card')
    var h3 = card && card.querySelector('h3')
    var title = h3 ? h3.textContent.trim() : 'this item'
    var dots = document.createElement('div')
    dots.className = 'photo-card__dots'
    dots.setAttribute('aria-hidden', 'true')
    shots.forEach(function () {
      dots.appendChild(document.createElement('i'))
    })
    photos.parentNode.insertBefore(dots, photos.nextSibling)
    var shown = -1
    function mark() {
      var at = Math.round(photos.scrollLeft / (photos.clientWidth || 1))
      at = Math.max(0, Math.min(shots.length - 1, at))
      if (at === shown) return
      shown = at
      ;[].forEach.call(dots.children, function (dot, i) {
        dot.classList.toggle('is-on', i === at)
      })
      photos.setAttribute(
        'aria-label',
        'Next photo of ' + title + ', showing ' + (at + 1) + ' of ' + shots.length,
      )
    }
    function next() {
      var to = (shown + 1) % shots.length
      photos.scrollTo({
        left: to * photos.clientWidth,
        behavior: reduceMotion.matches ? 'auto' : 'smooth',
      })
    }
    photos.setAttribute('data-turn', '')
    photos.setAttribute('role', 'button')
    photos.tabIndex = 0
    photos.addEventListener('scroll', mark, { passive: true })
    photos.addEventListener('click', next)
    photos.addEventListener('keydown', function (ev) {
      if (ev.key !== 'Enter' && ev.key !== ' ') return
      ev.preventDefault()
      next()
    })
    mark()
  }

  // A photo that fails to load leaves the card. A card left with none loses its photo cell, and
  // hark-cards.css then lays it out as a card without a photo.
  function setUp(photos) {
    ;[].slice.call(photos.querySelectorAll('img')).forEach(function (img) {
      if (img.complete && !img.naturalWidth) img.remove()
      else
        img.addEventListener('error', function () {
          drop(photos, img)
        })
    })
    if (!photos.querySelector('img')) photos.remove()
    else wire(photos)
  }

  // Rebuilds the photos without the failed one: a copy sheds the old handlers and dots.
  function drop(photos, img) {
    img.remove()
    var dots = photos.nextElementSibling
    if (dots && dots.classList.contains('photo-card__dots')) dots.remove()
    var fresh = bare(photos)
    photos.replaceWith(fresh)
    setUp(fresh)
  }

  // A copy of a card's photos without the attributes wire() added, ready to wire again.
  function bare(photos) {
    var copy = photos.cloneNode(true)
    ;['data-turn', 'role', 'tabindex', 'aria-label'].forEach(function (name) {
      copy.removeAttribute(name)
    })
    copy.scrollLeft = 0
    return copy
  }

  // A page's stylesheet shows a card as a tile by setting --photo-card-tile: 1 on it; a tile keeps
  // only part of the card, so a tap opens the whole card in the sheet.
  function isTile(card) {
    return getComputedStyle(card).getPropertyValue('--photo-card-tile').trim() === '1'
  }

  var FOCUSABLE = 'a[href], button, [tabindex="0"]'

  var OPENER = ['tabindex', 'role', 'aria-label']

  // A tile's name and price are its keyboard stop: a tile hides the card's text and links, so a
  // keyboard reaches them through the sheet. Whether a card is a tile follows the page's width, so
  // this runs again when the window resizes.
  function markTiles() {
    ;[].slice.call(document.querySelectorAll('.photo-card')).forEach(function (card) {
      var head = card.querySelector('.photo-card__head')
      if (!head) return
      if (!isTile(card)) {
        OPENER.forEach(function (name) {
          head.removeAttribute(name)
        })
        return
      }
      var h3 = card.querySelector('h3')
      head.setAttribute('tabindex', '0')
      head.setAttribute('role', 'button')
      head.setAttribute(
        'aria-label',
        'Show details for ' + (h3 ? h3.textContent.trim() : 'this item'),
      )
    })
  }

  function tileHead(el) {
    return el.closest ? el.closest('.photo-card__head[role="button"]') : null
  }

  // Enter or Space on a tile's name opens its sheet.
  function onKeyOpen(ev) {
    if (ev.key !== 'Enter' && ev.key !== ' ') return
    var head = tileHead(ev.target)
    if (!head || head.closest('.photo-card-sheet')) return
    ev.preventDefault()
    openSheet(head.closest('.photo-card'), true)
  }

  // For each element of a sheet's copy, the element of the card it was copied from.
  var copiedFrom = new WeakMap()

  // The card stays in its row, where the page's own code finds it and hears its taps. The sheet
  // shows a copy of it, passes a tap on the copy to the card (passTap), and copies the card again
  // whenever the page changes it. The sheet sits inside the card's own section, so that section's
  // styles still reach the copy. Focus moves to the close button, and back to the tile on close,
  // only for a keyboard, since a moved focus draws a ring around a tapped tile.
  function openSheet(card, byKeyboard) {
    var sheet = emptySheet(card)
    var panel = sheet.firstChild
    var close = panel.querySelector('.photo-card-sheet__close')
    var copy = copyOf(card)
    panel.appendChild(copy)
    ;(card.parentNode.closest('section') || document.body).appendChild(sheet)
    wirePhotos(copy)
    document.documentElement.style.overflow = 'hidden'
    requestAnimationFrame(function () {
      requestAnimationFrame(function () {
        sheet.classList.add('is-open')
      })
    })
    function stops() {
      return [].slice.call(panel.querySelectorAll(FOCUSABLE))
    }
    // Copies the card again and keeps the reader's place: the photo in view, how far the sheet is
    // scrolled, and which control has focus.
    function refresh() {
      var at = stops().indexOf(document.activeElement)
      var top = panel.scrollTop
      var next = copyOf(card)
      panel.insertBefore(next, copy)
      keepPhotos(copy, next)
      copy.remove()
      copy = next
      wirePhotos(copy)
      panel.scrollTop = top
      if (at >= 0) (stops()[at] || panel).focus({ preventScroll: true })
    }
    // A page may change its cards while the sheet is open. A change inside the card is copied to
    // the sheet. A page that redraws its cards drops this one, and the sheet then follows the card
    // drawn under the same id. It closes when there is none, or when the page removed the sheet.
    function follow(records) {
      if (!sheet.isConnected) return shut(false)
      var changed = records.some(function (record) {
        return card.contains(record.target)
      })
      if (card.isConnected && !changed) return
      var current = card.isConnected ? card : drawnAgain(card)
      if (!current) return shut(false)
      card = current
      refresh()
    }
    var changes = new MutationObserver(follow)
    changes.observe(document.body, {
      childList: true,
      subtree: true,
      attributes: true,
      characterData: true,
    })
    function shut(byKey) {
      changes.disconnect()
      sheet.classList.remove('is-open')
      document.documentElement.style.overflow = ''
      document.removeEventListener('keydown', onKey)
      setTimeout(
        function () {
          sheet.remove()
        },
        reduceMotion.matches ? 0 : 300,
      )
      var opener = card.querySelector('.photo-card__head[role="button"]')
      if (byKey && opener) opener.focus({ preventScroll: true })
      else if (panel.contains(document.activeElement)) document.activeElement.blur()
    }
    // While the sheet is open, Escape closes it and Tab stays inside it.
    function onKey(ev) {
      if (ev.key === 'Escape') return shut(true)
      if (ev.key !== 'Tab') return
      var first = stops()[0]
      var last = stops().pop()
      if (ev.shiftKey ? document.activeElement === first : document.activeElement === last) {
        ev.preventDefault()
        ;(ev.shiftKey ? last : first).focus()
      }
    }
    document.addEventListener('keydown', onKey)
    sheet.addEventListener('click', function (ev) {
      if (ev.target === sheet || ev.target.closest('.photo-card-sheet__close')) shut(isKeyPress(ev))
    })
    ;(byKeyboard ? close : panel).focus({ preventScroll: true })
  }

  // The sheet for a card, holding only its panel and close button: the dialog is named for the card.
  function emptySheet(card) {
    var sheet = document.createElement('div')
    sheet.className = 'photo-card-sheet'
    sheet.setAttribute('role', 'dialog')
    sheet.setAttribute('aria-modal', 'true')
    var h3 = card.querySelector('h3')
    sheet.setAttribute('aria-label', h3 ? h3.textContent.trim() : 'Item')
    var panel = document.createElement('div')
    panel.className = 'photo-card-sheet__panel'
    panel.tabIndex = -1
    var close = document.createElement('button')
    close.className = 'photo-card-sheet__close'
    close.type = 'button'
    close.setAttribute('aria-label', 'Close')
    // The app's close glyph (IconClose) at its 16px size, as in its 48px round close buttons.
    close.innerHTML =
      '<svg width="16" height="16" viewBox="0 0 16 16" fill="none" aria-hidden="true"><path stroke="currentColor" stroke-width="2" d="M13.66 13.658 2.347 2.345m0 11.32L13.66 2.352"/></svg>'
    var bar = document.createElement('div')
    bar.className = 'photo-card-sheet__bar'
    bar.appendChild(close)
    panel.appendChild(bar)
    sheet.appendChild(panel)
    return sheet
  }

  // A copy of a card for the sheet, with its photos ready to wire. It carries no ids, so a page
  // that looks an element up by id finds the card's own.
  function copyOf(card) {
    var copy = card.cloneNode(true)
    var originals = card.querySelectorAll('*')
    ;[].forEach.call(copy.querySelectorAll('*'), function (el, i) {
      copiedFrom.set(el, originals[i])
      el.removeAttribute('id')
    })
    copy.removeAttribute('id')
    ;[].slice.call(copy.querySelectorAll('.photo-card__dots')).forEach(function (dots) {
      dots.remove()
    })
    var head = copy.querySelector('.photo-card__head')
    if (head)
      OPENER.forEach(function (name) {
        head.removeAttribute(name)
      })
    var photos = copy.querySelector('.photo-card__photos')
    if (photos) photos.replaceWith(bare(photos))
    return copy
  }

  function wirePhotos(copy) {
    var photos = copy.querySelector('.photo-card__photos')
    if (photos) wire(photos)
  }

  // Moves the photos a reader is looking at from a sheet's copy into the one replacing it, so the
  // photo in view stays in view. A card whose photos the page changed shows its new ones instead.
  function keepPhotos(from, to) {
    var shown = from.querySelector('.photo-card__photos')
    var fresh = to.querySelector('.photo-card__photos')
    if (!shown || !fresh || photoList(shown) !== photoList(fresh)) return
    var left = shown.scrollLeft
    var dots = shown.nextElementSibling
    fresh.replaceWith(shown)
    if (dots && dots.classList.contains('photo-card__dots')) shown.after(dots)
    shown.scrollLeft = left
  }

  function photoList(photos) {
    return [].map
      .call(photos.querySelectorAll('img'), function (img) {
        return img.getAttribute('src')
      })
      .join('\n')
  }

  // The card a page drew in place of one it removed: the card on the page with the same id.
  function drawnAgain(card) {
    var found = card.id ? document.getElementById(card.id) : null
    return found && found.matches('.photo-card') ? found : null
  }

  // True while a tap on a sheet's copy is on its way to the card.
  var passing = false

  // A tap on a sheet's copy goes to the same element of the card in its row, so what the page
  // wired runs, whether it listens on the button, the card or the row. The copy's photos turn on
  // their own, and a Hark button answers on the copy: the page's runtime treats it as the card's.
  function passTap(ev) {
    var from = copiedFrom.get(ev.target)
    if (!from || ev.target.closest('.photo-card__photos, [data-hark-action]')) return
    ev.preventDefault()
    ev.stopPropagation()
    passing = true
    from.dispatchEvent(
      new MouseEvent('click', { bubbles: true, cancelable: true, detail: ev.detail }),
    )
    passing = false
  }

  // Taps reach a tile before its photos or links do. Its Hark button keeps its own action, and a
  // link elsewhere on the page that names a tile opens that tile's sheet.
  function onTap(ev) {
    if (passing) return
    if (ev.target.closest('.photo-card-sheet')) return passTap(ev)
    var named = ev.target.closest('a[href^="#"]')
    if (named) {
      var target = document.getElementById(named.getAttribute('href').slice(1))
      if (!target || !target.matches('.photo-card') || !isTile(target)) return
      ev.preventDefault()
      openSheet(target, isKeyPress(ev))
      return
    }
    var card = ev.target.closest('.photo-card')
    if (!card || !isTile(card) || ev.target.closest('.btn')) return
    ev.preventDefault()
    ev.stopPropagation()
    openSheet(card, isKeyPress(ev))
  }

  // A click that Enter or Space made on a button carries no click count.
  function isKeyPress(ev) {
    return ev.detail === 0
  }

  function init() {
    ;[].slice.call(document.querySelectorAll('.photo-card__photos')).forEach(setUp)
    markTiles()
    var pending = false
    window.addEventListener('resize', function () {
      if (pending) return
      pending = true
      requestAnimationFrame(function () {
        pending = false
        markTiles()
      })
    })
    document.addEventListener('click', onTap, true)
    document.addEventListener('keydown', onKeyOpen)
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init)
  else init()
})()
