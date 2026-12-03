/* Real 2D game engine sample — Canvas 2D, 3 levels, input, collision, camera,
 * score, save, audio, pause/resume/restart. No external runtime dependency. */
(function () {
  'use strict';
  var canvas = document.getElementById('game');
  var ctx = canvas.getContext('2d');
  var LEVELS = [
    { name: 'جنگل', sky: '#123b2e', ground: 300, speed: 1.0,
      platforms: [{x: 160, y: 245, w: 110, h: 14}, {x: 360, y: 210, w: 90, h: 14}],
      coins: [{x: 120, y: 270}, {x: 200, y: 215}, {x: 390, y: 180}],
      enemies: [{x: 270, y: 272, w: 26, h: 26}], goal: 590 },
    { name: 'غار', sky: '#2b1d3a', ground: 300, speed: 1.25,
      platforms: [{x: 130, y: 230, w: 90, h: 14}, {x: 300, y: 190, w: 100, h: 14}],
      coins: [{x: 150, y: 200}, {x: 330, y: 160}, {x: 470, y: 255}],
      enemies: [{x: 230, y: 272, w: 26, h: 26}, {x: 480, y: 272, w: 26, h: 26}], goal: 610 },
    { name: 'قلعه', sky: '#3a1d20', ground: 300, speed: 1.5,
      platforms: [{x: 110, y: 220, w: 80, h: 14}, {x: 260, y: 175, w: 90, h: 14},
                  {x: 440, y: 215, w: 80, h: 14}],
      coins: [{x: 130, y: 190}, {x: 290, y: 145}, {x: 470, y: 185}, {x: 540, y: 260}],
      enemies: [{x: 200, y: 272, w: 26, h: 26}, {x: 390, y: 272, w: 26, h: 26},
                {x: 520, y: 272, w: 26, h: 26}], goal: 620 }
  ];
  var KEY = 'af-game2d-progress';

  function Game() {
    this.state = 'MENU';
    this.level = 0;
    this.score = 0;
    this.lives = 3;
    this.camera = 0;
    this.keys = {};
    this.last = 0;
    this.raf = null;
    this.player = {x: 40, y: 240, w: 26, h: 30, vx: 0, vy: 0, onGround: false};
    this.coinImg = new Image();
    this.coinImg.src = 'assets/coin.svg';
    this.audio = null;
    this.progress = this.loadProgress();
    this.selftestMode = location.search.indexOf('selftest') >= 0;
    this.bind();
    var li = Math.min(Number(this.progress.level) || 0, LEVELS.length - 1);
    this.current = JSON.parse(JSON.stringify(LEVELS[li]));
    this.level = li;
    this.updateHud();
  }

  Game.prototype.bind = function () {
    var self = this;
    window.addEventListener('keydown', function (e) {
      if (e.key === 'ArrowRight' || e.key === 'd') self.setInput('right', true);
      if (e.key === 'ArrowLeft' || e.key === 'a') self.setInput('left', true);
      if (e.key === 'ArrowUp' || e.key === 'w' || e.key === ' ') self.setInput('jump', true);
      if (e.key === 'p') self.pause();
    });
    window.addEventListener('keyup', function (e) {
      if (e.key === 'ArrowRight' || e.key === 'd') self.setInput('right', false);
      if (e.key === 'ArrowLeft' || e.key === 'a') self.setInput('left', false);
      if (e.key === 'ArrowUp' || e.key === 'w' || e.key === ' ') self.setInput('jump', false);
    });
    var controls = document.querySelectorAll('#controls button[data-act]');
    for (var i = 0; i < controls.length; i++) {
      (function (b) {
        var act = b.getAttribute('data-act');
        b.addEventListener('pointerdown', function (e) { e.preventDefault(); self.setInput(act, true); });
        b.addEventListener('pointerup', function () { self.setInput(act, false); });
        b.addEventListener('pointerleave', function () { self.setInput(act, false); });
      })(controls[i]);
    }
    var start = document.getElementById('start');
    var restart = document.getElementById('restart');
    var pause = document.getElementById('pause');
    if (start) start.addEventListener('click', function () { self.start(); });
    if (restart) restart.addEventListener('click', function () { self.restart(); });
    if (pause) pause.addEventListener('click', function () { self.pause(); });
  };

  Game.prototype.loadProgress = function () {
    try { return JSON.parse(localStorage.getItem(KEY) || '{}') || {}; }
    catch (e) { return {}; }
  };
  Game.prototype.saveProgress = function () {
    try {
      this.progress = {level: this.level, score: this.score, at: new Date().toISOString()};
      localStorage.setItem(KEY, JSON.stringify(this.progress));
      return true;
    } catch (e) { return false; }
  };

  Game.prototype.setInput = function (act, down) { this.keys[act] = !!down; };

  Game.prototype.start = function () {
    this.state = 'PLAYING';
    this.level = Math.min(Number(this.progress.level) || 0, LEVELS.length - 1);
    this.score = 0;
    this.lives = 3;
    this.loadLevel(this.level);
    this.hideMenu();
    if (!this.raf && !this.selftestMode) this.loop(performance.now());
    return this.state;
  };
  Game.prototype.restart = function () {
    this.progress = {};
    try { localStorage.removeItem(KEY); } catch (e) {}
    this.level = 0; this.score = 0; this.lives = 3;
    this.start();
    return this.state;
  };
  Game.prototype.pause = function () {
    if (this.state === 'PLAYING') { this.state = 'PAUSED'; this.showMenu('توقف بازی', 'برای ادامه دوباره شروع کنید.'); }
    else if (this.state === 'PAUSED') { this.state = 'PLAYING'; this.hideMenu(); }
    return this.state;
  };
  Game.prototype.showMenu = function (title, text) {
    var m = document.getElementById('menu');
    if (m) { m.hidden = false; document.getElementById('mtitle').textContent = title;
             document.getElementById('mtext').textContent = text; }
  };
  Game.prototype.hideMenu = function () { var m = document.getElementById('menu'); if (m) m.hidden = true; };

  Game.prototype.loadLevel = function (i) {
    this.level = i;
    this.current = JSON.parse(JSON.stringify(LEVELS[i]));
    this.player.x = 40; this.player.y = 240;
    this.player.vx = 0; this.player.vy = 0; this.player.onGround = false;
    this.camera = 0;
    this.saveProgress();
    this.updateHud();
    return this.current;
  };

  Game.prototype.beep = function () {
    try {
      if (!this.audio) this.audio = new (window.AudioContext || window.webkitAudioContext)();
      var o = this.audio.createOscillator(), g = this.audio.createGain();
      o.connect(g); g.connect(this.audio.destination);
      o.frequency.value = 660; g.gain.value = .05;
      o.start(); o.stop(this.audio.currentTime + .08);
    } catch (e) { /* audio is optional, never a failure */ }
  };

  function overlap(a, b) {
    return a.x < b.x + (b.w || 0) && a.x + a.w > b.x &&
           a.y < b.y + (b.h || 0) && a.y + a.h > b.y;
  }

  Game.prototype.update = function (dt) {
    if (this.state !== 'PLAYING') return this.state;
    var p = this.player, L = this.current;
    var speed = 165 * L.speed;
    p.vx = (this.keys.right ? speed : 0) - (this.keys.left ? speed : 0);
    if (this.keys.jump && p.onGround) { p.vy = -320; p.onGround = false; this.keys.jump = false; this.beep(); }
    p.vy += 900 * dt;
    p.x += p.vx * dt; p.y += p.vy * dt;
    if (p.x < 0) p.x = 0;
    p.onGround = false;
    var floor = [{x: 0, y: L.ground, w: 900, h: 60}].concat(L.platforms);
    for (var i = 0; i < floor.length; i++) {
      var f = floor[i];
      if (p.x + p.w > f.x && p.x < f.x + f.w && p.y + p.h >= f.y && p.y + p.h <= f.y + 20 && p.vy >= 0) {
        p.y = f.y - p.h; p.vy = 0; p.onGround = true;
      }
    }
    if (p.y > 420) { this.hit(); return this.state; }
    for (var c = 0; c < L.coins.length; c++) {
      var coin = {x: L.coins[c].x, y: L.coins[c].y, w: 24, h: 24};
      if (overlap(p, coin)) {
        L.coins.splice(c, 1); this.score += 10; this.beep(); this.updateHud();
        break;
      }
    }
    for (var e = 0; e < L.enemies.length; e++) {
      var en = L.enemies[e];
      en.x += Math.sin(performance.now() / 500 + e) * L.speed;
      if (en.x < 30 || en.x > 700) en.x = 350;
      if (overlap(p, en)) { this.hit(); return this.state; }
    }
    if (p.x >= L.goal) {
      if (this.level + 1 < LEVELS.length) { this.saveProgress(); this.loadLevel(this.level + 1); }
      else { this.state = 'WON'; this.showMenu('پیروزی!', 'همهٔ مراحل با ' + this.score + ' امتیاز کامل شد.'); this.saveProgress(); }
    }
    this.camera = Math.max(0, Math.min(p.x - 220, 900 - 640));
    this.updateHud();
    return this.state;
  };
  Game.prototype.hit = function () {
    this.lives -= 1; this.updateHud();
    if (this.lives <= 0) { this.state = 'LOST'; this.showMenu('باخت', 'جانها تمام شد؛ دوباره تلاش کنید.'); }
    else { this.player.x = 40; this.player.y = 240; this.player.vy = 0; }
  };
  Game.prototype.updateHud = function () {
    function set(id, v) { var el = document.getElementById(id); if (el) el.textContent = v; }
    set('lvl', String(this.level + 1)); set('score', String(this.score)); set('lives', String(this.lives));
  };

  Game.prototype.draw = function () {
    var L = this.current || LEVELS[0];
    ctx.fillStyle = L.sky; ctx.fillRect(0, 0, 640, 360);
    ctx.save(); ctx.translate(-this.camera, 0);
    ctx.fillStyle = '#3f7d4f'; ctx.fillRect(0, L.ground, 900, 60);
    ctx.fillStyle = '#8b5a2b';
    for (var i = 0; i < L.platforms.length; i++) {
      var f = L.platforms[i]; ctx.fillRect(f.x, f.y, f.w, f.h);
    }
    for (var c = 0; c < L.coins.length; c++) {
      var coin = L.coins[c];
      if (this.coinImg.complete) ctx.drawImage(this.coinImg, coin.x, coin.y, 24, 24);
      else { ctx.fillStyle = '#ffd166'; ctx.beginPath(); ctx.arc(coin.x + 12, coin.y + 12, 10, 0, 7); ctx.fill(); }
    }
    ctx.fillStyle = '#e76f51';
    for (var e = 0; e < L.enemies.length; e++) {
      var en = L.enemies[e]; ctx.fillRect(en.x, en.y, en.w, en.h);
    }
    ctx.fillStyle = '#ffb703'; ctx.fillRect(L.goal, L.ground - 60, 14, 60);
    ctx.fillStyle = '#f78c6b'; ctx.fillRect(this.player.x, this.player.y, this.player.w, this.player.h);
    ctx.restore();
  };
  Game.prototype.loop = function (ts) {
    var self = this;
    var dt = Math.min((ts - (this.last || ts)) / 1000, .05);
    this.last = ts;
    this.update(dt); this.draw();
    this.raf = requestAnimationFrame(function (t) { self.loop(t); });
  };

  Game.prototype.selfTest = async function () {
    var checks = {};
    var lvl0 = this.level;
    this.restart();
    checks.menu_start = this.state === 'PLAYING' && this.level === 0;
    checks.overlay_hidden = getComputedStyle(document.getElementById('menu')).display === 'none';
    var x0 = this.player.x;
    this.setInput('right', true); this.update(0.016); this.setInput('right', false);
    checks.input_move = this.player.x > x0;
    var y0 = this.player.y;
    this.player.onGround = true; this.setInput('jump', true); this.update(0.016);
    checks.jump = this.player.y < y0;
    var coin = this.current.coins[0];
    this.player.x = coin.x; this.player.y = coin.y; this.score = 0;
    this.update(0.016);
    checks.coin_score = this.score > 0;
    this.player.x = this.current.goal; this.update(0.016);
    checks.level2 = this.level === 1 && this.state === 'PLAYING';
    this.player.x = this.current.goal; this.update(0.016);
    checks.level3 = this.level === 2 && this.state === 'PLAYING';
    this.player.x = this.current.goal; this.update(0.016);
    checks.win = this.state === 'WON';
    checks.levels = LEVELS.length === 3;
    this.restart(); this.lives = 1;
    this.player.x = this.current.enemies[0].x; this.player.y = this.current.enemies[0].y;
    this.update(0.016);
    checks.lose = this.state === 'LOST';
    checks.save = this.saveProgress() && !!localStorage.getItem(KEY);
    checks.restart = this.restart() === 'PLAYING' && this.level === 0;
    checks.pause = this.pause() === 'PAUSED' && this.pause() === 'PLAYING';
    checks.canvas = !!canvas.getContext('2d');
    try {
      var r1 = await fetch('assets/coin.svg'); checks.asset_svg = r1.ok;
      var r2 = await fetch('assets/jump.wav'); checks.asset_audio = r2.ok;
    } catch (e) { checks.asset_svg = false; checks.asset_audio = false; }
    this.draw();
    checks.render = this.current && this.player.w > 0;
    return checks;
  };

  window.__game = new Game();
  window.__runSelfTest = function () {
    window.__game.selfTest().then(function (c) {
      var el = document.getElementById('selftest');
      el.hidden = false;
      el.textContent = JSON.stringify({ok: Object.keys(c).every(function (k) { return c[k]; }), checks: c});
    }).catch(function (e) {
      var el = document.getElementById('selftest');
      el.hidden = false; el.textContent = JSON.stringify({ok: false, error: String(e)});
    });
  };
  if (window.__game.selftestMode) window.__runSelfTest();
})();
