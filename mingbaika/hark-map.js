/* Page behavior for Hark's map: the map image put inline so its colors follow the theme, pin labels kept from covering each other, a map whose pins link to photo cards turned into the cards' map view, and a live map a person can pan and zoom laid over the image. style-gates: data */
;(function () {
  'use strict'

  var smooth = matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth'
  var all = function (root, sel) {
    return [].slice.call(root.querySelectorAll(sel))
  }

  // The map ships as an image; read inline, the page's colors reach its streets and water.
  function inline(img) {
    fetch(img.src)
      .then(function (r) {
        return r.ok ? r.text() : ''
      })
      .then(function (text) {
        var doc = new DOMParser().parseFromString(text, 'image/svg+xml')
        var svg = doc.documentElement
        if (!svg || svg.nodeName.toLowerCase() !== 'svg') return
        svg.setAttribute('class', 'map__img')
        svg.setAttribute('aria-hidden', 'true')
        img.replaceWith(document.importNode(svg, true))
      })
      .catch(function (err) {
        console.warn('hark-map: the map stays an image', err)
      })
  }

  function overlaps(a, b) {
    return a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom
  }

  // Each label sits under its pin; one that would cover a pin or an earlier label, or leave the
  // visible map, moves above its pin, and one that still would is hidden, leaving the pin's number.
  function placeLabels(map) {
    var pins = all(map, '.map__pin:not([hidden])')
    // An inset keeps a lit pin's ring, drawn outside its bubble, on the map too.
    var edge = (map.querySelector('.map__stage') || map).getBoundingClientRect()
    var box = {
      left: edge.left + 8,
      right: edge.right - 8,
      top: edge.top + 8,
      bottom: edge.bottom - 8,
    }
    separatePins(pins, box)
    var taken = pins.map(function (pin) {
      return pin.getBoundingClientRect()
    })
    var credit = map.querySelector('.map__credit')
    if (credit) taken.push(credit.getBoundingClientRect())
    pins.forEach(function (pin) {
      var label = pin.querySelector('.map__label')
      if (!label) return
      pin.classList.remove('is-label-above', 'is-label-quiet')
      var fits = function () {
        var r = label.getBoundingClientRect()
        return (
          inside(r, box) &&
          !taken.some(function (t) {
            return overlaps(r, t)
          })
        )
      }
      if (!fits()) pin.classList.add('is-label-above')
      if (!fits()) {
        pin.classList.remove('is-label-above')
        pin.classList.add('is-label-quiet')
        return
      }
      taken.push(label.getBoundingClientRect())
    })
  }

  // inside reports whether rect lies within box.
  function inside(rect, box) {
    return (
      rect.left >= box.left &&
      rect.right <= box.right &&
      rect.top >= box.top &&
      rect.bottom <= box.bottom
    )
  }

  // Pins for places a block apart would overlap, so a pin that would touch an earlier one moves to sit
  // beside it: away from it, then to either side, then past it, taking the first spot that is clear
  // and on the visible map. With no such spot it stays where its place is.
  function separatePins(pins, box) {
    var placed = []
    pins.forEach(function (pin) {
      pin.style.setProperty('--nx', '0px')
      pin.style.setProperty('--ny', '0px')
      var r = pin.getBoundingClientRect()
      var hit = placed.filter(function (p) {
        return overlaps(r, p)
      })[0]
      if (hit) {
        var cx = (r.left + r.right) / 2
        var cy = (r.top + r.bottom) / 2
        var hx = (hit.left + hit.right) / 2
        var hy = (hit.top + hit.bottom) / 2
        var len = Math.hypot(cx - hx, cy - hy) || 1
        var ux = (cx - hx) / len || 1
        var uy = (cy - hy) / len
        var dirs = [
          [ux, uy],
          [-uy, ux],
          [uy, -ux],
          [-ux, -uy],
        ]
        for (var i = 0; i < dirs.length; i++) {
          // Far enough along dirs[i] that the two boxes clear on the axis it mostly runs along.
          var reach = Math.min(
            Math.abs(dirs[i][0]) > 0.01
              ? ((r.width + hit.right - hit.left) / 2 + 4) / Math.abs(dirs[i][0])
              : Infinity,
            Math.abs(dirs[i][1]) > 0.01
              ? ((r.height + hit.bottom - hit.top) / 2 + 4) / Math.abs(dirs[i][1])
              : Infinity,
          )
          var dx = hx + dirs[i][0] * reach - cx
          var dy = hy + dirs[i][1] * reach - cy
          var moved = {
            left: r.left + dx,
            right: r.right + dx,
            top: r.top + dy,
            bottom: r.bottom + dy,
          }
          var clear = !placed.some(function (p) {
            return overlaps(moved, p)
          })
          if (clear && inside(moved, box)) {
            pin.style.setProperty('--nx', dx + 'px')
            pin.style.setProperty('--ny', dy + 'px')
            r = pin.getBoundingClientRect()
            break
          }
        }
      }
      placed.push(r)
    })
  }

  // The photo card each pin links to, or null when any pin links to none.
  function linkedCards(map) {
    var cards = all(map, '.map__pin').map(function (pin) {
      var card = document.getElementById((pin.getAttribute('href') || '').slice(1))
      return card && card.classList.contains('photo-card') ? card : null
    })
    return cards.length > 1 && cards.every(Boolean) ? cards : null
  }

  function text(card, sel) {
    var el = card.querySelector(sel)
    return el ? el.textContent.trim() : ''
  }

  // A compact copy of a photo card for the strip over the map: its first photo, rank, name, meta,
  // price and actions.
  function stripCard(card) {
    var item = document.createElement('article')
    item.className = 'map__card'
    item.dataset.key = card.id
    var photo = card.querySelector('.photo-card__photos img')
    if (photo) {
      var img = document.createElement('img')
      img.src = photo.currentSrc || photo.src
      img.alt = ''
      img.className = 'map__card-photo'
      item.appendChild(img)
    }
    var body = document.createElement('div')
    body.className = 'map__card-body'
    ;[
      ['map__card-rank', text(card, '.photo-card__rank')],
      ['map__card-name', text(card, 'h3')],
      ['map__card-meta', text(card, '.photo-card__meta')],
    ].forEach(function (part) {
      if (!part[1]) return
      var p = document.createElement('p')
      p.className = part[0]
      p.textContent = part[1]
      body.appendChild(p)
    })
    var price = card.querySelector('.photo-card__price')
    if (price && price.textContent.trim()) body.appendChild(copyPrice(price))
    body.appendChild(stripActions(card))
    item.appendChild(body)
    return item
  }

  // The price keeps its markup, so an old price the card strikes out stays struck out.
  function copyPrice(price) {
    var p = document.createElement('p')
    p.className = 'map__card-price'
    ;[].forEach.call(price.childNodes, function (node) {
      p.appendChild(node.cloneNode(true))
    })
    return p
  }

  // PRESS_ATTRS are what a press reads off a Hark button: the action, and the card it names when
  // the button sits on many. Must equal ACTION and ITEM in services/agent/internal/api/site_runtime.js.
  var PRESS_ATTRS = ['data-hark-action', 'data-hark-item']

  // Smaller copies of a card's actions: its Hark button, which Hark reveals only to the page's
  // owner, and its store or booking link, which is the card body's last link.
  function stripActions(card) {
    var row = document.createElement('div')
    row.className = 'map__card-actions'
    var ask = card.querySelector('[data-hark-action]')
    if (ask) {
      var b = document.createElement('a')
      b.className = 'map__card-link'
      PRESS_ATTRS.forEach(function (name) {
        if (ask.hasAttribute(name)) b.setAttribute(name, ask.getAttribute(name))
      })
      b.textContent = ask.textContent.trim()
      row.appendChild(b)
    }
    var site = all(card, '.photo-card__body > a[href]').pop()
    if (site) {
      var a = document.createElement('a')
      a.className = ask ? 'link map__card-site' : 'map__card-link'
      a.href = site.href
      a.textContent = site.textContent.trim()
      if (site.target) a.target = site.target
      if (site.rel) a.rel = site.rel
      row.appendChild(a)
    }
    return row
  }

  // The Gallery and Map switch above the cards.
  function viewSwitch(show) {
    var bar = document.createElement('div')
    bar.className = 'view-switch'
    bar.setAttribute('role', 'radiogroup')
    bar.setAttribute('aria-label', 'Show as')
    ;['Gallery', 'Map'].forEach(function (name, i) {
      var b = document.createElement('button')
      b.type = 'button'
      b.textContent = name
      b.setAttribute('role', 'radio')
      b.setAttribute('aria-checked', String(i === 0))
      b.addEventListener('click', function () {
        all(bar, 'button').forEach(function (o) {
          o.setAttribute('aria-checked', String(o === b))
        })
        show(name === 'Map')
      })
      bar.appendChild(b)
    })
    return bar
  }

  // The share of a map view's height kept clear at its foot for the strip: cardStripFrame in
  // internal/tools/website/site_lookup_map.go.
  var STRIP_SHARE = 0.3

  // The strip lies over the map's foot only when its tallest card fits the band the map keeps
  // clear. Otherwise it runs under the map, as on a phone, so no card is cut short.
  function fitStrip(map, strip) {
    map.classList.remove('map--below')
    var pad = getComputedStyle(strip)
    var room =
      map.clientHeight * STRIP_SHARE - parseFloat(pad.paddingTop) - parseFloat(pad.paddingBottom)
    map.classList.add('map--below')
    var tallest = Math.max.apply(
      null,
      all(strip, '.map__card').map(function (card) {
        return card.offsetHeight
      }),
    )
    map.classList.toggle('map--below', tallest > room)
  }

  // A map whose pins link to photo cards becomes their map view: a switch shows the cards or the
  // map, and on the map a strip of the cards runs along its foot. Swiping the strip lights the
  // middle card's pin; a pin or a card brings that card to the middle.
  function mapView(map, cards) {
    var row = cards[0].closest('.photo-cards')
    if (!row) return
    var pins = all(map, '.map__pin')
    var strip = document.createElement('div')
    strip.className = 'map__strip'
    var items = cards.map(function (card) {
      return strip.appendChild(stripCard(card))
    })
    // The map and its pins move into a stage of the map's own shape, so a strip laid under it on a
    // phone leaves the pins where the map put them.
    var stage = document.createElement('div')
    stage.className = 'map__stage'
    var frame = stage.appendChild(document.createElement('div'))
    frame.className = 'map__frame'
    ;[].slice.call(map.childNodes).forEach(function (node) {
      frame.appendChild(node)
    })
    map.appendChild(stage)
    map.classList.add('map--view')
    map.appendChild(strip)

    var light = function (key) {
      pins.forEach(function (pin, i) {
        pin.classList.toggle('is-lit', cards[i].id === key)
      })
      items.forEach(function (item) {
        item.classList.toggle('is-lit', item.dataset.key === key)
      })
    }
    // While a tap scrolls the strip to its card, the cards it passes are not lit along the way.
    var steering = false
    var release
    var stopSteering = function () {
      steering = false
      clearTimeout(release)
    }
    strip.addEventListener('scrollend', stopSteering)
    var centre = function (key) {
      var item = items.filter(function (it) {
        return it.dataset.key === key
      })[0]
      light(key)
      if (!item) return
      steering = true
      clearTimeout(release)
      release = setTimeout(stopSteering, 1000)
      strip.scrollTo({
        left: item.offsetLeft - (strip.clientWidth - item.offsetWidth) / 2,
        behavior: smooth,
      })
    }
    pins.forEach(function (pin, i) {
      pin.addEventListener('click', function (ev) {
        ev.preventDefault()
        centre(cards[i].id)
      })
    })
    items.forEach(function (item) {
      item.addEventListener('click', function (ev) {
        if (!ev.target.closest('a')) centre(item.dataset.key)
      })
    })
    var ticking = false
    strip.addEventListener(
      'scroll',
      function () {
        if (ticking || steering) return
        ticking = true
        requestAnimationFrame(function () {
          ticking = false
          var mid = strip.scrollLeft + strip.clientWidth / 2
          var near = items.reduce(function (a, b) {
            return Math.abs(b.offsetLeft + b.offsetWidth / 2 - mid) <
              Math.abs(a.offsetLeft + a.offsetWidth / 2 - mid)
              ? b
              : a
          })
          // At either end of the strip its end card is the one meant, wherever the middle falls.
          if (strip.scrollLeft <= 1) near = items[0]
          else if (strip.scrollLeft + strip.clientWidth >= strip.scrollWidth - 1)
            near = items[items.length - 1]
          light(near.dataset.key)
        })
      },
      { passive: true },
    )

    var show = function (onMap) {
      map.hidden = !onMap
      row.hidden = onMap
      if (onMap) {
        fitStrip(map, strip)
        light(items[0].dataset.key)
        placeLabels(map)
      }
    }
    window.addEventListener('resize', function () {
      if (map.hidden) return
      fitStrip(map, strip)
      placeLabels(map)
    })
    // A web font that arrives late changes the cards' height, so the strip is fitted again.
    if (document.fonts)
      document.fonts.ready.then(function () {
        if (!map.hidden) fitStrip(map, strip)
      })
    var first = map.compareDocumentPosition(row) & Node.DOCUMENT_POSITION_FOLLOWING ? map : row
    first.parentNode.insertBefore(viewSwitch(show), first)
    show(false)
  }

  // MapLibre GL JS draws the live map. Version 6 ships only as ES modules, which the site bundler
  // cannot put inline, so the page loads it from MAPLIBRE when a map first comes into view.
  var MAPLIBRE = 'https://unpkg.com/maplibre-gl@6.21.0/dist/maplibre-gl'
  // OpenFreeMap serves the tiles the map image was drawn from, and the fonts for the live map's names.
  var OPENFREEMAP = 'https://tiles.openfreemap.org'
  // The live map pans PAN_MARGIN times the image's width and height past each of the image's
  // edges, and zooms in to MAX_ZOOM.
  var PAN_MARGIN = 1
  var MAX_ZOOM = 18
  // A Mercator map ends at this latitude, north and south. MapLibre refuses bounds past 90.
  var MERCATOR_MAX_LATITUDE = 85.051129
  // The image's width in its own units. Must equal imageWidth in internal/placemap/view.go.
  var IMAGE_WIDTH = 1200
  // The roads and rail the map draws and their widths in the image's units. They must equal
  // roadClasses in internal/placemap/draw.go, so the live map opens looking like the image.
  var ROAD_WIDTHS = {
    motorway: 5,
    trunk: 4.5,
    primary: 4,
    secondary: 3.2,
    tertiary: 2.6,
    minor: 1.6,
  }
  var RAIL_WIDTH = 1.2
  // A line gets LINE_GROWTH times wider with each zoom level in. Streets double in length, so
  // lines thin against them.
  var LINE_GROWTH = 1.5
  // A feature's name in Latin script when the tiles carry one, else its local name.
  var FEATURE_NAME = ['coalesce', ['get', 'name:latin'], ['get', 'name']]

  // The site bundler refuses a script with a line that starts with import (containsImportStatement
  // in services/sandbox/internal/htmlbundle/walk.go), so the call stays behind a return.
  function importModule(url) {
    return import(url)
  }

  var library
  function loadMapLibre() {
    if (library) return library
    var styles = new Promise(function (resolve, reject) {
      var link = document.createElement('link')
      link.rel = 'stylesheet'
      link.href = MAPLIBRE + '.css'
      link.onload = resolve
      link.onerror = function () {
        link.remove()
        reject(new Error('hark-map: ' + link.href + ' did not load'))
      }
      document.head.appendChild(link)
    })
    library = Promise.all([importModule(MAPLIBRE + '.mjs'), styles]).then(function (loaded) {
      return loaded[0]
    })
    // A failed load is forgotten, so the next map to come into view tries again.
    library.catch(function () {
      library = null
    })
    return library
  }

  // A page color token as an rgba() string, the form MapLibre takes. A canvas reads any color the
  // browser knows, light-dark() included.
  function pageColor(map, token) {
    var probe = map.appendChild(document.createElement('i'))
    probe.style.color = 'var(' + token + ')'
    var ctx = document.createElement('canvas').getContext('2d')
    ctx.fillStyle = getComputedStyle(probe).color
    probe.remove()
    ctx.fillRect(0, 0, 1, 1)
    var px = ctx.getImageData(0, 0, 1, 1).data
    return 'rgba(' + px[0] + ',' + px[1] + ',' + px[2] + ',' + px[3] / 255 + ')'
  }

  // A match expression giving each road class its width on the image times factor, and 0 for any
  // other class.
  function roadWidths(factor) {
    var match = ['match', ['get', 'class']]
    Object.keys(ROAD_WIDTHS).forEach(function (cls) {
      match.push(cls, ROAD_WIDTHS[cls] * factor)
    })
    return match.concat(0)
  }

  // A line as wide on the page as it is on the image while the map is at openingZoom, and
  // LINE_GROWTH times wider with each level in. widthAt gives the line's width on the image times
  // a factor, and imageScale is the page pixels to one of the image's units.
  function lineWidth(widthAt, openingZoom, imageScale) {
    var at = function (zoom) {
      return widthAt(imageScale * Math.pow(LINE_GROWTH, zoom - openingZoom))
    }
    return ['interpolate', ['exponential', LINE_GROWTH], ['zoom'], 0, at(0), MAX_ZOOM, at(MAX_ZOOM)]
  }

  // The live map's look: the image's, with street and place names added. Its layers must equal what
  // layerClass and roadClasses in internal/placemap/draw.go draw, and its colors are the --map-*
  // tokens in hark-map.css.
  function liveStyle(map, openingZoom, imageScale) {
    var color = function (token) {
      return pageColor(map, token)
    }
    var classIn = function (classes) {
      return ['in', ['get', 'class'], ['literal', classes]]
    }
    var layer = function (id, type, sourceLayer, filter, paint, layout) {
      var l = { id: id, type: type, source: 'osm', 'source-layer': sourceLayer, paint: paint }
      if (filter) l.filter = filter
      if (layout) l.layout = layout
      return l
    }
    var parkFill = { 'fill-color': color('--map-park') }
    var roundEnds = { 'line-cap': 'round', 'line-join': 'round' }
    var nameText = function (haloToken) {
      return {
        'text-color': color('--text-secondary'),
        'text-halo-color': color(haloToken),
        'text-halo-width': 1.5,
      }
    }
    var railWidth = function (factor) {
      return RAIL_WIDTH * factor
    }
    return {
      version: 8,
      glyphs: OPENFREEMAP + '/fonts/{fontstack}/{range}.pbf',
      sources: { osm: { type: 'vector', url: OPENFREEMAP + '/planet' } },
      layers: [
        { id: 'land', type: 'background', paint: { 'background-color': color('--map-land') } },
        layer('park', 'fill', 'park', null, parkFill),
        layer('green', 'fill', 'landcover', classIn(['grass', 'wood']), parkFill),
        layer('grounds', 'fill', 'landuse', classIn(['cemetery', 'pitch', 'stadium']), parkFill),
        layer('water', 'fill', 'water', null, { 'fill-color': color('--map-water') }),
        layer(
          'road',
          'line',
          'transportation',
          classIn(Object.keys(ROAD_WIDTHS)),
          {
            'line-color': color('--map-road'),
            'line-width': lineWidth(roadWidths, openingZoom, imageScale),
          },
          roundEnds,
        ),
        layer('rail', 'line', 'transportation', classIn(['rail', 'transit']), {
          'line-color': color('--map-rail'),
          'line-width': lineWidth(railWidth, openingZoom, imageScale),
          // MapLibre counts a dash in line widths. The image's rail is 4 on and 3 off in its own units.
          'line-dasharray': [4 / RAIL_WIDTH, 3 / RAIL_WIDTH],
        }),
        layer('street-name', 'symbol', 'transportation_name', null, nameText('--map-road'), {
          'symbol-placement': 'line',
          'text-field': FEATURE_NAME,
          'text-font': ['Noto Sans Regular'],
          'text-size': 11,
        }),
        layer(
          'place-name',
          'symbol',
          'place',
          ['!', classIn(['continent', 'country', 'state'])],
          nameText('--map-land'),
          {
            'text-field': FEATURE_NAME,
            'text-font': ['Noto Sans Bold'],
            'text-size': 12,
            'text-max-width': 8,
          },
        ),
      ],
    }
  }

  // MapLibre reports a load when no tile arrived too, so a loaded live map is checked for the
  // streets liveStyle's road layer reads.
  function holdsStreets(liveMap) {
    return liveMap.querySourceFeatures('osm', { sourceLayer: 'transportation' }).length > 0
  }

  // How far the live map pans: the image's bounds, widened on each side by PAN_MARGIN times its
  // width and height, and kept on the Mercator map.
  function panLimits(bounds) {
    var w = (bounds[2] - bounds[0]) * PAN_MARGIN
    var h = (bounds[3] - bounds[1]) * PAN_MARGIN
    return [
      bounds[0] - w,
      Math.max(bounds[1] - h, -MERCATOR_MAX_LATITUDE),
      bounds[2] + w,
      Math.min(bounds[3] + h, MERCATOR_MAX_LATITUDE),
    ]
  }

  // The options a live map opens with. It starts on the image's view. A page scrolls past its map,
  // so the wheel zooms only with Ctrl or Command held and a touch pan takes two fingers. The
  // figure's .map__credit already credits the map, so MapLibre adds no credit of its own.
  function liveMapOptions(container, bounds) {
    return {
      container: container,
      bounds: bounds,
      fitBoundsOptions: { padding: 0 },
      maxBounds: panLimits(bounds),
      maxZoom: MAX_ZOOM,
      attributionControl: false,
      cooperativeGestures: true,
      dragRotate: false,
      pitchWithRotate: false,
      touchPitch: false,
    }
  }

  // A pin's spot on the map as shares of its width and height. A pin the lookup did not place has none.
  function spot(pin) {
    return ['--x', '--y'].map(function (axis) {
      return parseFloat(pin.style.getPropertyValue(axis))
    })
  }

  // Each pin stays on the place it marks. Before the live map first moves, the pin's spot on the
  // image is read as a point on the live map, and its --x and --y follow that point from then on.
  function followPins(liveMap, map, container) {
    var pins = all(map, '.map__pin:not([hidden])').filter(function (pin) {
      return spot(pin).every(isFinite)
    })
    var places = pins.map(function (pin) {
      var at = spot(pin)
      return liveMap.unproject([at[0] * container.clientWidth, at[1] * container.clientHeight])
    })
    liveMap.on('move', function () {
      // A hidden map has no size to place pins on. Showing it again fires move, which places them.
      if (!container.clientWidth) return
      pins.forEach(function (pin, i) {
        var at = liveMap.project(places[i])
        pin.style.setProperty('--x', at.x / container.clientWidth)
        pin.style.setProperty('--y', at.y / container.clientHeight)
      })
    })
    liveMap.on('moveend', function () {
      if (container.clientWidth) placeLabels(map)
    })
  }

  // Until a person moves the live map it shows what the image shows, at whatever size the page
  // gives it.
  function refitUntilMoved(liveMap, container, bounds) {
    var moved = false
    liveMap.on('movestart', function (ev) {
      if (ev.originalEvent) moved = true
    })
    liveMap.on('resize', function () {
      if (!moved && container.clientWidth) liveMap.fitBounds(bounds, { padding: 0, animate: false })
    })
  }

  // The live map takes the page's colors again when its theme changes: hark.js sets data-theme on
  // the root for a chosen theme, and the system's theme shows when it sets none.
  function followTheme(restyle) {
    new MutationObserver(restyle).observe(document.documentElement, {
      attributes: true,
      attributeFilter: ['data-theme'],
    })
    matchMedia('(prefers-color-scheme: dark)').addEventListener('change', restyle)
  }

  // drawLive lays a live map over the map image, opening on the image's view. The live map stays
  // out of sight until it holds streets, so the image shows until then, and for good when the
  // tiles never arrive. A live map that fails part way is taken off the page.
  function drawLive(lib, map, bounds) {
    var image = map.querySelector('.map__img')
    if (!image) return
    var container = document.createElement('div')
    container.className = 'map__live'
    container.style.visibility = 'hidden'
    image.after(container)
    var liveMap
    try {
      liveMap = new lib.Map(liveMapOptions(container, bounds))
      liveMap.once('load', function () {
        if (holdsStreets(liveMap)) container.style.visibility = ''
      })
      // The live map stays north up, as the image is.
      liveMap.touchZoomRotate.disableRotation()
      liveMap.keyboard.disableRotation()
      liveMap.addControl(new lib.NavigationControl({ showCompass: false }), 'top-left')
      var openingZoom = liveMap.getZoom()
      var imageScale = container.clientWidth / IMAGE_WIDTH
      var restyle = function () {
        liveMap.setStyle(liveStyle(map, openingZoom, imageScale))
      }
      restyle()
      followPins(liveMap, map, container)
      refitUntilMoved(liveMap, container, bounds)
      followTheme(restyle)
    } catch (err) {
      if (liveMap) liveMap.remove()
      container.remove()
      throw err
    }
  }

  // A map that carries its image's bounds (data-map-bounds, written by
  // internal/tools/website/site_lookup_map.go as west,south,east,north) goes live the first time
  // it is on screen.
  function goLive(map) {
    var bounds = (map.getAttribute('data-map-bounds') || '').split(',').map(Number)
    if (bounds.length !== 4 || bounds.some(isNaN)) return
    var seen = new IntersectionObserver(function (entries) {
      var onScreen = entries.some(function (entry) {
        return entry.isIntersecting
      })
      if (!onScreen) return
      seen.disconnect()
      loadMapLibre()
        .then(function (lib) {
          // A map hidden while the library loaded has no size to draw at, so it waits to be seen again.
          if (!map.clientWidth) return seen.observe(map)
          drawLive(lib, map, bounds)
        })
        .catch(function (err) {
          console.warn('hark-map: no live map, so the map stays an image', err)
        })
    })
    seen.observe(map)
  }

  function init() {
    all(document, '.map[data-map-drawn]').forEach(function (map) {
      var img = map.querySelector('img.map__img')
      if (img) inline(img)
      goLive(map)
      var cards = linkedCards(map)
      if (cards) {
        mapView(map, cards)
        return
      }
      placeLabels(map)
      window.addEventListener('resize', function () {
        placeLabels(map)
      })
    })
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init)
  else init()
})()
