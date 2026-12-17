/* PeerRoom: phone-to-phone rooms for Fill the Grid, outside Claude.
   Gives the page the same small interface it uses inside Claude:
     room.join(name) -> { presence(patch), peers(), onPeers(fn), connected(), leave() }
   Built on PeerJS (WebRTC). The first phone into a room becomes the hub: every other phone
   connects to it, sends its own status, and the hub shares everyone's status with everyone.
   If the hub drops, the remaining phones elect a new one by racing for the room's id. */
(function () {
  'use strict';
  var PREFIX = 'fill-the-grid-v1-';
  var OPTS = window.__PEER_OPTS || { debug: 0 };
  function err(code, message) { var e = new Error(message); e.code = code; return e; }
  function clone(o) { return JSON.parse(JSON.stringify(o)); }

  function makeRoom(name) {
    var me = Math.random().toString(36).slice(2, 10);
    var mine = {}, others = new Map(), handlers = [], snap = Object.freeze([]), lastSent = new Map();
    var peer = null, hubConn = null, isHub = false, conns = new Map(), left = false, lastHub = 0, timer = null, connected = false, starting = false;

    function rebuild() {
      var list = [Object.freeze({ peer: me, by: null, isMe: true, sameTab: true, kind: 'viewer', guest: false, presence: Object.freeze(clone(mine)), updatedAt: Date.now() })];
      others.forEach(function (o, k) { list.push(Object.freeze({ peer: k, by: null, isMe: false, sameTab: false, kind: 'viewer', guest: false, presence: o.frozen, updatedAt: o.at })); });
      return Object.freeze(list);
    }
    function deliver(force) {
      var prev = lastSent, now = new Map(), joined = [], updated = [], gone = [];
      snap = rebuild();
      snap.forEach(function (p) { now.set(p.peer, p); var q = prev.get(p.peer); if (!q) joined.push(p); else if (JSON.stringify(q.presence) !== JSON.stringify(p.presence)) updated.push(p); });
      prev.forEach(function (q, k) { if (!now.has(k)) gone.push(q); });
      lastSent = now;
      if (!force && !joined.length && !updated.length && !gone.length) return;
      var change = Object.freeze({ peers: snap, joined: Object.freeze(joined), left: Object.freeze(gone), updated: Object.freeze(updated) });
      handlers.slice().forEach(function (h) { try { h(change); } catch (e) { console.error(e); } });
    }
    function setOther(k, p) {
      var json = JSON.stringify(p || {}), o = others.get(k);
      if (!o || o.json !== json) others.set(k, { json: json, frozen: Object.freeze(JSON.parse(json)), at: Date.now() });
    }
    function everyone() { var all = {}; all[me] = mine; others.forEach(function (o, k) { all[k] = JSON.parse(o.json); }); return all; }
    function hubBroadcast() {
      if (!isHub) return;
      var msg = { k: 'all', all: everyone() };
      conns.forEach(function (c) { if (c.open) try { c.send(msg); } catch (e) {} });
    }
    function sendMine() { if (hubConn && hubConn.open) try { hubConn.send({ k: 'pres', id: me, p: mine }); } catch (e) {} }

    function becomeHub() {
      if (left || starting) return; starting = true;
      try { if (peer) peer.destroy(); } catch (e) {}
      isHub = false; hubConn = null; conns = new Map();
      var p = peer = new window.Peer(PREFIX + name, OPTS);
      p.on('open', function () { if (p !== peer) return; starting = false; isHub = true; connected = true; others.clear(); deliver(); });
      p.on('connection', function (c) {
        c.on('data', function (m) {
          if (!m || m.k !== 'pres' || typeof m.id !== 'string') return;
          c._id = m.id; conns.set(m.id, c); c._seen = Date.now();
          setOther(m.id, m.p); deliver(); hubBroadcast();
        });
        c.on('open', hubBroadcast);
        c.on('close', function () { if (c._id && conns.get(c._id) === c) { conns.delete(c._id); others.delete(c._id); deliver(); hubBroadcast(); } });
        c.on('error', function () {});
      });
      p.on('error', function (e) {
        if (p !== peer) return; starting = false;
        if (e && e.type === 'unavailable-id') { becomeClient(); return; }   // someone else is the hub
        retryLater();
      });
      p.on('disconnected', function () { if (p === peer && !left) try { p.reconnect(); } catch (e) {} });
    }
    function becomeClient() {
      if (left) return;
      try { if (peer) peer.destroy(); } catch (e) {}
      isHub = false; connected = false;
      var p = peer = new window.Peer(undefined, OPTS);
      p.on('open', function () {
        if (p !== peer) return;
        var c = hubConn = p.connect(PREFIX + name, { reliable: true });
        c.on('open', function () { connected = true; lastHub = Date.now(); sendMine(); });
        c.on('data', function (m) {
          if (!m || m.k !== 'all' || !m.all) return;
          lastHub = Date.now(); var keep = new Set();
          Object.keys(m.all).forEach(function (k) { if (k !== me) { keep.add(k); setOther(k, m.all[k]); } });
          others.forEach(function (_, k) { if (!keep.has(k)) others.delete(k); });
          deliver();
        });
        c.on('close', function () { if (c === hubConn) { connected = false; others.clear(); deliver(); retryLater(true); } });
        c.on('error', function () {});
      });
      p.on('error', function (e) {
        if (p !== peer) return;
        if (e && e.type === 'peer-unavailable') { retryLater(true); return; }   // no hub: race to become it
        retryLater();
      });
    }
    function retryLater(asHub) {
      if (left) return;
      setTimeout(function () { if (!left) (asHub ? becomeHub : becomeHub)(); }, 400 + Math.random() * 1600);
    }
    timer = setInterval(function () {
      if (left) return;
      if (isHub) hubBroadcast();
      else { sendMine(); if (hubConn && connected && Date.now() - lastHub > 12000) { try { hubConn.close(); } catch (e) {} } }
    }, 3000);
    addEventListener('pagehide', function () { try { if (peer) peer.destroy(); } catch (e) {} });

    becomeHub();
    setTimeout(function () { deliver(true); }, 0);
    return {
      name: name,
      presence: function (patch) {
        if (!patch || typeof patch !== 'object') return Promise.reject(err('invalid_argument', 'patch'));
        var next = Object.assign({}, mine);
        Object.keys(patch).forEach(function (k) { if (patch[k] === null) delete next[k]; else next[k] = patch[k]; });
        mine = clone(next);
        if (isHub) { deliver(); hubBroadcast(); } else { sendMine(); deliver(); }
        return Promise.resolve();
      },
      peers: function () { return snap; },
      onPeers: function (h) { handlers.push(h); return function () { var i = handlers.indexOf(h); if (i >= 0) handlers.splice(i, 1); }; },
      connected: function () { return connected; },
      leave: function () { left = true; clearInterval(timer); try { if (peer) peer.destroy(); } catch (e) {} handlers.length = 0; return Promise.resolve(); }
    };
  }

  var rooms = {};
  window.PeerRoom = {
    join: function (name) {
      if (!window.Peer) return Promise.reject(err('upstream_error', 'PeerJS did not load'));
      if (!/^[a-z0-9][a-z0-9_.-]{0,47}$/.test(name)) return Promise.reject(err('invalid_argument', 'room name'));
      if (!rooms[name] || rooms[name]._left) rooms[name] = makeRoom(name);
      var r = rooms[name], leave = r.leave;
      r.leave = function () { r._left = true; delete rooms[name]; return leave(); };
      return Promise.resolve(r);
    }
  };
})();
