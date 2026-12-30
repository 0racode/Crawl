/* Crawlit reader features: ratings, comments, likes, reading tools.
   Talks to Supabase through public functions only (see tools/supabase-schema.sql).
   Config comes from window.CRAWLIT = { url, key, book, episode, episodes }. */
(function () {
  'use strict';
  var C = window.CRAWLIT || {};
  var doc = document;

  // ---------- small helpers ----------
  function store(k, v) {
    try {
      if (v === undefined) return localStorage.getItem(k);
      localStorage.setItem(k, v);
    } catch (e) { return null; }
    return v;
  }
  function uuid() {
    if (window.crypto && crypto.randomUUID) return crypto.randomUUID();
    return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, function (c) {
      var r = Math.random() * 16 | 0;
      return (c === 'x' ? r : (r & 3 | 8)).toString(16);
    });
  }
  function $(sel, root) { return (root || doc).querySelector(sel); }
  function $all(sel, root) { return Array.prototype.slice.call((root || doc).querySelectorAll(sel)); }
  function el(tag, props, kids) {
    var n = doc.createElement(tag);
    props = props || {};
    Object.keys(props).forEach(function (k) {
      if (k === 'class') n.className = props[k];
      else if (k === 'text') n.textContent = props[k];
      else if (k.slice(0, 2) === 'on') n.addEventListener(k.slice(2), props[k]);
      else n.setAttribute(k, props[k]);
    });
    (kids || []).forEach(function (c) { if (c) n.appendChild(c); });
    return n;
  }
  function stars(n) {
    n = Math.round(n || 0);
    return '\u2605\u2605\u2605\u2605\u2605'.slice(0, n) + '\u2606\u2606\u2606\u2606\u2606'.slice(0, 5 - n);
  }
  function ago(iso) {
    var s = Math.max(1, Math.floor((Date.now() - new Date(iso).getTime()) / 1000));
    if (s < 60) return 'just now';
    var m = Math.floor(s / 60); if (m < 60) return m + ' min ago';
    var h = Math.floor(m / 60); if (h < 24) return h + ' hr ago';
    var d = Math.floor(h / 24); if (d < 30) return d + (d === 1 ? ' day ago' : ' days ago');
    return new Date(iso).toLocaleDateString();
  }

  // ---------- reading tools: text size and theme (work offline, no server) ----------
  function applyPrefs() {
    var fs = parseFloat(store('crawlit_fs')) || 1;
    doc.documentElement.style.setProperty('--fs', fs);
    var th = store('crawlit_theme');
    if (th === 'light' || th === 'dark') doc.documentElement.setAttribute('data-theme', th);
    else doc.documentElement.removeAttribute('data-theme');
  }
  function initTools() {
    $all('[data-act]').forEach(function (b) {
      b.addEventListener('click', function () {
        var act = b.getAttribute('data-act');
        var fs = parseFloat(store('crawlit_fs')) || 1;
        if (act === 'bigger') store('crawlit_fs', String(Math.min(1.5, +(fs + 0.1).toFixed(2))));
        if (act === 'smaller') store('crawlit_fs', String(Math.max(0.85, +(fs - 0.1).toFixed(2))));
        if (act === 'theme') {
          var cur = store('crawlit_theme') || 'auto';
          store('crawlit_theme', cur === 'auto' ? 'dark' : cur === 'dark' ? 'light' : 'auto');
        }
        applyPrefs();
      });
    });
  }

  // ---------- reading progress and "continue reading" ----------
  function initProgress() {
    var bar = $('#progress');
    if (!bar) return;
    function upd() {
      var h = doc.documentElement.scrollHeight - window.innerHeight;
      bar.style.width = (h > 0 ? Math.min(100, window.scrollY / h * 100) : 0) + '%';
    }
    window.addEventListener('scroll', upd, { passive: true });
    upd();
  }
  function recordLast() {
    if (C.book && C.episode) store('crawlit_last_' + C.book, String(C.episode));
  }
  function initContinue() {
    var link = $('#continue');
    if (!link || !C.book || C.episode) return;
    var n = parseInt(store('crawlit_last_' + C.book), 10);
    if (n) {
      link.href = 'episodes/episode-' + ('0' + n).slice(-2) + '.html';
      link.textContent = 'Continue: Episode ' + n;
      link.hidden = false;
    }
  }
  function initShare() {
    $all('[data-share]').forEach(function (b) {
      b.addEventListener('click', function () {
        var data = { title: doc.title, url: location.href.split('#')[0] };
        if (navigator.share) {
          navigator.share(data).catch(function () {});
        } else if (navigator.clipboard) {
          navigator.clipboard.writeText(data.url).then(function () {
            var t = b.textContent; b.textContent = 'Link copied'; setTimeout(function () { b.textContent = t; }, 1800);
          });
        } else {
          window.prompt('Copy this link', data.url);
        }
      });
    });
  }

  // ---------- Supabase (public functions only) ----------
  var enabled = !!(C.url && C.key);
  var device = store('crawlit_device');
  if (!device) { device = uuid(); store('crawlit_device', device); }

  function rpc(fn, args) {
    return fetch(C.url.replace(/\/$/, '') + '/rest/v1/rpc/' + fn, {
      method: 'POST',
      headers: { 'apikey': C.key, 'Content-Type': 'application/json' },
      body: JSON.stringify(args || {})
    }).then(function (r) {
      if (!r.ok) throw new Error('http ' + r.status);
      return r.json();
    });
  }
  var ERRORS = {
    name_required: 'Please type your name (1 to 40 characters).',
    comment_length: 'Please write between 1 and 1000 characters.',
    slow_down: 'You are posting very quickly. Please wait a few minutes.',
    busy: 'The site is busy right now. Please try again soon.',
    bad_request: 'Something was missing. Please check and try again.',
    unknown_book: 'This story is not set up for comments yet.'
  };
  function errText(r) { return ERRORS[r && r.error] || 'Something went wrong. Please try again.'; }

  // ----- library: average rating on each card -----
  function initLibrary() {
    var cells = $all('[data-book-rating]');
    if (!cells.length) return;
    rpc('crawlit_library_stats').then(function (rows) {
      cells.forEach(function (c) {
        var row = rows.filter(function (r) { return r.book_slug === c.getAttribute('data-book-rating'); })[0];
        if (row && row.rating_count > 0) {
          c.textContent = stars(row.rating_avg) + ' ' + row.rating_avg + ' (' + row.rating_count + (row.rating_count === 1 ? ' rating)' : ' ratings)');
        } else {
          c.textContent = 'No ratings yet';
        }
      });
    }).catch(function () {});
  }

  // ----- rating widget (book page) -----
  function initRating(stats, me) {
    var root = $('#rate');
    if (!root) return;
    var summary = el('p', { class: 'rate-summary' });
    var chosen = (me && me.stars) || 0;
    var name = (me && me.name) || store('crawlit_name') || '';
    var msg = el('p', { class: 'form-msg', role: 'status' });

    function showSummary(avg, count) {
      summary.textContent = count > 0
        ? stars(avg) + '  ' + avg + ' out of 5 \u00b7 ' + count + (count === 1 ? ' rating' : ' ratings')
        : 'No ratings yet. Be the first to rate this story.';
    }
    showSummary(stats && stats.rating_avg, stats ? stats.rating_count : 0);

    var starBtns = [];
    var starRow = el('div', { class: 'star-row', role: 'radiogroup', 'aria-label': 'Your rating' });
    function paint() {
      starBtns.forEach(function (b, i) {
        b.textContent = i < chosen ? '\u2605' : '\u2606';
        b.setAttribute('aria-checked', String(i + 1 === chosen));
      });
    }
    for (var i = 1; i <= 5; i++) {
      (function (n) {
        var b = el('button', { type: 'button', class: 'star', role: 'radio', 'aria-label': n + (n === 1 ? ' star' : ' stars') });
        b.addEventListener('click', function () { chosen = n; paint(); });
        starBtns.push(b); starRow.appendChild(b);
      })(i);
    }
    paint();

    var nameInput = el('input', { type: 'text', maxlength: '40', placeholder: 'Your name', autocomplete: 'name', 'aria-label': 'Your name' });
    nameInput.value = name;
    var send = el('button', { type: 'button', class: 'btn' , text: (me && me.stars) ? 'Update rating' : 'Submit rating' });
    send.addEventListener('click', function () {
      msg.textContent = '';
      var nm = nameInput.value.trim();
      if (!chosen) { msg.textContent = 'Tap a star first.'; return; }
      if (!nm) { msg.textContent = ERRORS.name_required; return; }
      send.disabled = true;
      rpc('crawlit_rate_book', { p_book: C.book, p_name: nm, p_stars: chosen, p_device: device }).then(function (r) {
        send.disabled = false;
        if (!r.ok) { msg.textContent = errText(r); return; }
        store('crawlit_name', nm);
        showSummary(r.rating_avg, r.rating_count);
        send.textContent = 'Update rating';
        msg.textContent = 'Thank you, ' + nm + '! You gave ' + chosen + (chosen === 1 ? ' star.' : ' stars.');
      }).catch(function () { send.disabled = false; msg.textContent = errText(); });
    });
    root.appendChild(el('h2', { text: 'Rate this story' }));
    root.appendChild(summary);
    root.appendChild(starRow);
    root.appendChild(nameInput);
    root.appendChild(el('div', {}, [send]));
    root.appendChild(msg);
  }

  // ----- comments (book page: whole story; episode page: that episode) -----
  function initComments(me) {
    var root = $('#comments');
    if (!root) return;
    var episode = C.episode || null;
    var PAGE = 50, offset = 0;
    var list = el('div', { class: 'cm-list' });
    var more = el('button', { type: 'button', class: 'btn alt', text: 'Load more', hidden: '' });
    var open = el('button', { type: 'button', class: 'btn', text: 'Write a comment' });
    var form = el('form', { class: 'cm-form', hidden: '', novalidate: '' });
    var nameIn = el('input', { type: 'text', maxlength: '40', placeholder: 'Your name', autocomplete: 'name', 'aria-label': 'Your name', required: '' });
    nameIn.value = (me && me.name) || store('crawlit_name') || '';
    var body = el('textarea', { rows: '4', maxlength: '1000', placeholder: episode ? 'What did you think of this episode?' : 'What do you think of this story?', 'aria-label': 'Your comment', required: '' });
    var count = el('span', { class: 'cm-count', text: '0 / 1000' });
    var trap = el('input', { type: 'text', name: 'website', tabindex: '-1', autocomplete: 'off', 'aria-hidden': 'true', class: 'trap' });
    var submit = el('button', { type: 'submit', class: 'btn', text: 'Post comment' });
    var msg = el('p', { class: 'form-msg', role: 'status' });
    form.appendChild(nameIn); form.appendChild(body);
    form.appendChild(el('div', { class: 'cm-row' }, [count, submit]));
    form.appendChild(trap); form.appendChild(msg);
    body.addEventListener('input', function () { count.textContent = body.value.length + ' / 1000'; });
    open.addEventListener('click', function () {
      form.hidden = !form.hidden;
      open.textContent = form.hidden ? 'Write a comment' : 'Cancel';
      if (!form.hidden) (nameIn.value ? body : nameIn).focus();
    });

    function item(c, top) {
      var li = el('article', { class: 'cm' }, [
        el('div', { class: 'cm-head' }, [el('strong', { text: c.reader_name }), el('span', { text: ' \u00b7 ' + ago(c.created_at) })]),
        el('p', { text: c.body })
      ]);
      if (top) list.insertBefore(li, list.firstChild); else list.appendChild(li);
    }
    function load() {
      return rpc('crawlit_get_comments', { p_book: C.book, p_episode: episode, p_limit: PAGE, p_offset: offset }).then(function (rows) {
        if (offset === 0) list.textContent = '';
        rows.forEach(function (r) { item(r, false); });
        offset += rows.length;
        more.hidden = rows.length < PAGE;
        if (offset === 0) list.appendChild(el('p', { class: 'hint', text: 'No comments yet. Be the first to share your thoughts.' }));
      }).catch(function () {
        list.textContent = '';
        list.appendChild(el('p', { class: 'hint', text: 'Comments could not load right now.' }));
      });
    }
    more.addEventListener('click', load);

    form.addEventListener('submit', function (e) {
      e.preventDefault();
      msg.textContent = '';
      var nm = nameIn.value.trim(), tx = body.value.trim();
      if (!nm) { msg.textContent = ERRORS.name_required; nameIn.focus(); return; }
      if (!tx) { msg.textContent = ERRORS.comment_length; body.focus(); return; }
      submit.disabled = true; submit.textContent = 'Sending...';
      rpc('crawlit_post_comment', { p_book: C.book, p_episode: episode, p_name: nm, p_body: tx, p_device: device, p_website: trap.value }).then(function (r) {
        submit.disabled = false; submit.textContent = 'Post comment';
        if (!r.ok) { msg.textContent = errText(r); return; }
        store('crawlit_name', nm);
        if (r.comment) {
          var empty = $('.hint', list); if (empty) empty.remove();
          item(r.comment, true); offset += 1;
        }
        body.value = ''; count.textContent = '0 / 1000';
        form.hidden = true; open.textContent = 'Write a comment';
        var ok = el('p', { class: 'form-msg ok', text: 'Thank you! Your comment is posted.' });
        root.insertBefore(ok, list); setTimeout(function () { ok.remove(); }, 4000);
      }).catch(function () {
        submit.disabled = false; submit.textContent = 'Post comment'; msg.textContent = errText();
      });
    });

    root.appendChild(el('h2', { text: episode ? 'Reader comments' : 'Reader feedback' }));
    root.appendChild(el('p', { class: 'hint', text: 'Tell the author what you think. Please be kind.' }));
    root.appendChild(open); root.appendChild(form); root.appendChild(list); root.appendChild(more);
    load();
  }

  // ----- like button (episode page) -----
  function initLike(stats, me) {
    var b = $('#like');
    if (!b || !C.episode) return;
    var ep = (stats && stats.episodes || []).filter(function (e) { return e.episode === C.episode; })[0];
    var likes = ep ? ep.likes : 0;
    var liked = !!(me && me.liked_episodes && me.liked_episodes.indexOf(C.episode) >= 0);
    function paint() {
      b.textContent = (liked ? '\u2665 ' : '\u2661 ') + likes;
      b.setAttribute('aria-pressed', String(liked));
      b.classList.toggle('on', liked);
    }
    paint();
    b.addEventListener('click', function () {
      b.disabled = true;
      rpc('crawlit_toggle_like', { p_book: C.book, p_episode: C.episode, p_device: device }).then(function (r) {
        b.disabled = false;
        if (r.ok) { liked = r.liked; likes = r.likes; paint(); }
      }).catch(function () { b.disabled = false; });
    });
  }

  // ----- episode list: comment and like counts (book page) -----
  function fillEpisodeStats(stats) {
    if (!stats) return;
    $all('[data-ep-stats]').forEach(function (s) {
      var n = parseInt(s.getAttribute('data-ep-stats'), 10);
      var e = (stats.episodes || []).filter(function (x) { return x.episode === n; })[0];
      if (e && (e.comments || e.likes)) {
        s.textContent = '\u2665 ' + e.likes + '   \u2022   ' + e.comments + (e.comments === 1 ? ' comment' : ' comments');
      }
    });
  }

  // ---------- start ----------
  applyPrefs();
  initTools();
  initShare();
  initProgress();
  recordLast();
  initContinue();

  if (!enabled) {
    $all('#rate,#comments,#like').forEach(function (n) { n.remove(); });
    return;
  }
  if ($('[data-book-rating]')) initLibrary();
  if (C.book) {
    Promise.all([
      rpc('crawlit_book_stats', { p_book: C.book }).catch(function () { return null; }),
      rpc('crawlit_my_state', { p_book: C.book, p_device: device }).catch(function () { return null; })
    ]).then(function (res) {
      var stats = res[0], me = res[1];
      if (!C.episode) { initRating(stats, me); fillEpisodeStats(stats); }
      initLike(stats, me);
      initComments(me);
    });
  }
})();
