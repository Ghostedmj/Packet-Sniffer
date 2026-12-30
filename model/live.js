{
// ===================== Live demo: build real packet bytes, decode them like sniffer.py =====================
const PCAP_B64 = "{{PCAP}}";
const $ = id => document.getElementById(id);
const esc = s => String(s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;

// ---------- byte helpers ----------
const u16 = n => [(n >> 8) & 255, n & 255];
const u32 = n => [(n >>> 24) & 255, (n >>> 16) & 255, (n >>> 8) & 255, n & 255];
const ip4 = s => s.split('.').map(Number);
const macb = s => s.split(':').map(h => parseInt(h, 16));
const str = s => [...s].map(c => c.charCodeAt(0) & 255);
const rnd = n => Array.from({length: n}, () => Math.random() * 256 | 0);
const csum = b => { let s = 0; for (let i = 0; i < b.length; i += 2) s += (b[i] << 8) + (b[i + 1] || 0); while (s >> 16) s = (s & 0xffff) + (s >> 16); return ~s & 0xffff; };

// ---------- packet builders ----------
const ME = '192.168.1.23', SRV = '203.0.113.80', DNS = '192.168.1.1';
const MAC_ME = '3c:22:fb:1a:7e:01', MAC_GW = '00:1b:2c:3d:4e:5f';
let ipid = 0x3a10;
function frame(src, dst, proto, l4, ttl = 64) {
  const toMe = dst === ME;
  const ip = [0x45, 0, ...u16(20 + l4.length), ...u16(ipid++ & 0xffff), 0x40, 0, ttl, proto, 0, 0, ...ip4(src), ...ip4(dst)];
  const c = csum(ip); ip[10] = c >> 8; ip[11] = c & 255;
  const eth = [...macb(toMe ? MAC_ME : MAC_GW), ...macb(toMe ? MAC_GW : MAC_ME), 0x08, 0x00];
  return new Uint8Array([...eth, ...ip, ...l4]);
}
const pseudo = (src, dst, proto, len) => [...ip4(src), ...ip4(dst), 0, proto, ...u16(len)];
function tcp(src, dst, sp, dp, seq, ack, flags, data = [], win = 502) {
  const F = {FIN: 1, SYN: 2, RST: 4, PSH: 8, ACK: 16};
  const fl = flags.split(',').reduce((a, f) => a | F[f], 0);
  const h = [...u16(sp), ...u16(dp), ...u32(seq), ...u32(ack), 0x50, fl, ...u16(win), 0, 0, 0, 0, ...data];
  const c = csum([...pseudo(src, dst, 6, h.length), ...h]); h[16] = c >> 8; h[17] = c & 255;
  return frame(src, dst, 6, h);
}
function udp(src, dst, sp, dp, data) {
  const h = [...u16(sp), ...u16(dp), ...u16(8 + data.length), 0, 0, ...data];
  const c = csum([...pseudo(src, dst, 17, h.length), ...h]) || 0xffff; h[6] = c >> 8; h[7] = c & 255;
  return frame(src, dst, 17, h);
}
function icmp(src, dst, type, code, rest, ttl) {
  const h = [type, code, 0, 0, ...rest]; const c = csum(h); h[2] = c >> 8; h[3] = c & 255;
  return frame(src, dst, 1, h, ttl);
}

// a TCP conversation: handshake, request/response exchange, close
function conversation(sp, dp, req, resp) {
  let a = Math.random() * 2 ** 32 >>> 0, b = Math.random() * 2 ** 32 >>> 0, out = [];
  out.push([tcp(ME, SRV, sp, dp, a, 0, 'SYN', [], 64240), 0]);
  out.push([tcp(SRV, ME, dp, sp, b, a + 1, 'SYN,ACK', [], 65535), 38]);
  a++; b++;
  out.push([tcp(ME, SRV, sp, dp, a, b, 'ACK'), 1]);
  out.push([tcp(ME, SRV, sp, dp, a, b, 'PSH,ACK', req), 2]); a += req.length;
  out.push([tcp(SRV, ME, dp, sp, b, a, 'ACK'), 37]);
  for (const r of resp) { out.push([tcp(SRV, ME, dp, sp, b, a, 'PSH,ACK', r), 60]); b += r.length; out.push([tcp(ME, SRV, sp, dp, a, b, 'ACK'), 1]); }
  out.push([tcp(ME, SRV, sp, dp, a, b, 'FIN,ACK'), 30]);
  out.push([tcp(SRV, ME, dp, sp, b, a + 1, 'FIN,ACK'), 38]);
  out.push([tcp(ME, SRV, sp, dp, a + 1, b + 1, 'ACK'), 1]);
  return out;
}
const eport = () => 49152 + (Math.random() * 16000 | 0);
const dnsName = n => n.split('.').flatMap(l => [l.length, ...str(l)]).concat(0);
const SCEN = {
  http() {
    const html = '<!doctype html><html><head><title>Example</title></head><body><h1>Hello from the server</h1></body></html>';
    return conversation(eport(), 80,
      str(`GET / HTTP/1.1\r\nHost: example.test\r\nUser-Agent: curl/8.5\r\nAccept: */*\r\n\r\n`),
      [str(`HTTP/1.1 200 OK\r\nContent-Type: text/html\r\nContent-Length: ${html.length}\r\n\r\n` + html)]);
  },
  https() {
    const hello = [0x16, 3, 1, 0, 0xc0, 1, 0, 0, 0xbc, 3, 3, ...rnd(32), 0x20, ...rnd(32), 0, 2, 0x13, 1, 1, 0, 0, 0x91, ...rnd(145)];
    return conversation(eport(), 443, hello, [[0x16, 3, 3, 0, 0x7a, ...rnd(122)], [0x17, 3, 3, 1, 0, ...rnd(256)]]);
  },
  dns() {
    const id = rnd(2), sp = eport(), q = [...dnsName('example.test'), 0, 1, 0, 1];
    return [[udp(ME, DNS, sp, 53, [...id, 1, 0, 0, 1, 0, 0, 0, 0, 0, 0, ...q]), 0],
            [udp(DNS, ME, 53, sp, [...id, 0x81, 0x80, 0, 1, 0, 1, 0, 0, 0, 0, ...q, 0xc0, 0x0c, 0, 1, 0, 1, ...u32(300), 0, 4, ...ip4(SRV)]), 24]];
  },
  ping() {
    const id = rnd(2), out = [];
    for (let s = 1; s <= 3; s++) {
      const data = [...rnd(8), ...Array.from({length: 48}, (_, i) => 0x10 + i)];
      out.push([icmp(ME, SRV, 8, 0, [...id, ...u16(s), ...data], 64), s === 1 ? 0 : 960]);
      out.push([icmp(SRV, ME, 0, 0, [...id, ...u16(s), ...data], 54), 38]);
    }
    return out;
  },
  closed() {
    const u = udp(ME, SRV, eport(), 5353, str('hello from udp'));
    return [[u, 0], [icmp(SRV, ME, 3, 3, [0, 0, 0, 0, ...u.slice(14, 14 + 28)], 54), 39]];
  },
  real() {
    const b = Uint8Array.from(atob(PCAP_B64), c => c.charCodeAt(0)), dv = new DataView(b.buffer), out = [];
    let o = 24, last = null;
    while (o + 16 <= b.length) {
      const t = dv.getUint32(o, true) + dv.getUint32(o + 4, true) / 1e6, n = dv.getUint32(o + 8, true);
      out.push([b.slice(o + 16, o + 16 + n), last === null ? 0 : Math.max(1, (t - last) * 1000)]); last = t; o += 16 + n;
    }
    return out;
  }
};

// ---------- decoder (mirrors sniffer.py) ----------
const FLAGS = [[1, 'FIN'], [2, 'SYN'], [4, 'RST'], [8, 'PSH'], [16, 'ACK'], [32, 'URG']];
const ICMPN = {0: 'echo-reply', 8: 'echo-request', 3: 'unreachable', 11: 'time-exceeded'};
const hexs = (b, a, z) => [...b.slice(a, z)].map(x => x.toString(16).padStart(2, '0'));
const mac = (b, a) => hexs(b, a, a + 6).join(':');
const ipstr = (b, a) => [...b.slice(a, a + 4)].join('.');
const prev = p => [...p.slice(0, 32)].map(c => c >= 32 && c < 127 ? String.fromCharCode(c) : '.').join('');
function decode(b) {
  const dv = new DataView(b.buffer, b.byteOffset, b.byteLength), L = [];
  const type = dv.getUint16(12);
  L.push({name: 'Ethernet', c: '#a3a3a3', a: 0, z: 14, f: [['Destination MAC', mac(b, 0), 0, 6], ['Source MAC', mac(b, 6), 6, 12], ['EtherType', '0x' + type.toString(16).padStart(4, '0') + (type === 0x800 ? ' (IPv4)' : ''), 12, 14]]});
  const d = {L, b, len: b.length};
  if (type !== 0x0800) { d.proto = 'ETH'; d.detail = `${mac(b, 6)} -> ${mac(b, 0)} type=0x${type.toString(16).padStart(4, '0')}`; d.payload = b.slice(14); return d; }
  const ihl = (b[14] & 15) * 4, tot = dv.getUint16(16), P = b[23], ip = 14, end = Math.min(b.length, 14 + tot);
  d.src = ipstr(b, 26); d.dst = ipstr(b, 30); d.ttl = b[22];
  d.proto = {1: 'ICMP', 6: 'TCP', 17: 'UDP'}[P] || String(P);
  L.push({name: 'IPv4', c: '#fde68a', a: ip, z: ip + ihl, f: [['Version / header length', `${b[14] >> 4} / ${ihl} bytes`, 14, 15], ['Total length', tot, 16, 18], ['Identification', '0x' + dv.getUint16(18).toString(16), 18, 20], ['TTL', d.ttl, 22, 23], ['Protocol', `${P} (${d.proto})`, 23, 24], ['Header checksum', '0x' + dv.getUint16(24).toString(16).padStart(4, '0'), 24, 26], ['Source IP', d.src, 26, 30], ['Destination IP', d.dst, 30, 34]]});
  const t = ip + ihl;
  if (P === 6) {
    const sp = dv.getUint16(t), dp = dv.getUint16(t + 2), seq = dv.getUint32(t + 4), ack = dv.getUint32(t + 8), of = dv.getUint16(t + 12), win = dv.getUint16(t + 14), off = (of >> 12) * 4;
    const fl = FLAGS.filter(([bit]) => of & bit).map(x => x[1]);
    d.sport = sp; d.dport = dp; d.payload = b.slice(t + off, end);
    d.detail = `${d.src}:${sp} -> ${d.dst}:${dp} [${fl.join(',')}] seq=${seq} win=${win} len=${d.payload.length}`;
    L.push({name: 'TCP', c: '#7cc4ff', a: t, z: t + off, f: [['Source port', sp, t, t + 2], ['Destination port', dp, t + 2, t + 4], ['Sequence number', seq, t + 4, t + 8], ['Ack number', ack, t + 8, t + 12], ['Header length / flags', `${off} bytes / ${fl.join(', ') || 'none'}`, t + 12, t + 14], ['Window', win, t + 14, t + 16], ['Checksum', '0x' + dv.getUint16(t + 16).toString(16).padStart(4, '0'), t + 16, t + 18]]});
  } else if (P === 17) {
    const sp = dv.getUint16(t), dp = dv.getUint16(t + 2);
    d.sport = sp; d.dport = dp; d.payload = b.slice(t + 8, end);
    d.detail = `${d.src}:${sp} -> ${d.dst}:${dp} len=${d.payload.length}`;
    L.push({name: 'UDP', c: '#d8b4fe', a: t, z: t + 8, f: [['Source port', sp, t, t + 2], ['Destination port', dp, t + 2, t + 4], ['Length', dv.getUint16(t + 4), t + 4, t + 6], ['Checksum', '0x' + dv.getUint16(t + 6).toString(16).padStart(4, '0'), t + 6, t + 8]]});
  } else if (P === 1) {
    const ty = b[t], co = b[t + 1]; d.payload = b.slice(t + 4, end);
    d.detail = `${d.src} -> ${d.dst} ${ICMPN[ty] ?? ty} ttl=${d.ttl}`;
    L.push({name: 'ICMP', c: '#fdba74', a: t, z: t + 4, f: [['Type', `${ty} (${ICMPN[ty] ?? '?'})`, t, t + 1], ['Code', co + (ty === 3 && co === 3 ? ' (port unreachable)' : ''), t + 1, t + 2], ['Checksum', '0x' + dv.getUint16(t + 2).toString(16).padStart(4, '0'), t + 2, t + 4]]});
  } else { d.payload = b.slice(t, end); d.detail = `${d.src} -> ${d.dst} proto=${d.proto}`; }
  if (d.payload.length) {
    const a = end - d.payload.length, p = d.payload;
    let what = `"${prev(p)}"`;
    if (p[0] === 0x16 || p[0] === 0x17) what = p[0] === 0x16 ? 'TLS handshake — encrypted, unreadable' : 'TLS application data — encrypted';
    else if (d.sport === 53 || d.dport === 53) what = 'DNS ' + (p[2] & 0x80 ? 'answer' : 'query') + ' for ' + dnsQ(p);
    L.push({name: 'Payload', c: '#86efac', a, z: end, f: [[`${p.length} bytes`, what, a, end]]});
  }
  return d;
}
function dnsQ(p) { let o = 12, n = []; while (p[o] && n.length < 10) { n.push(String.fromCharCode(...p.slice(o + 1, o + 1 + p[o]))); o += p[o] + 1; } return n.join('.') || '?'; }

// ---------- capture state & filters ----------
let pkts = [], shown = 0, t0 = null, sel = null, timers = [], seen = 0;
const F = () => ({proto: $('fproto').value, port: parseInt($('fport').value) || 0, host: $('fhost').value.trim(), pay: $('fpay').checked});
function pass(d, f) {
  if (d.proto === 'ETH') return !(f.proto || f.port || f.host);
  if (f.proto && d.proto.toLowerCase() !== f.proto) return false;
  if (f.host && f.host !== d.src && f.host !== d.dst) return false;
  if (f.port && (d.proto === 'ICMP' || (f.port !== d.sport && f.port !== d.dport))) return false;
  return true;
}
function line(d, n) {
  const f = F(), det = esc(d.detail).replace(/\[[A-Z,]*\]/, x => `<span class="fl">${x}</span>`);
  let h = `<span class="dim">${String(n).padStart(4)} ${d.t.toFixed(3).padStart(7)}s  </span><span class="${esc(d.proto)}">${esc(d.proto.padEnd(4))}</span> ${det}`;
  if (f.pay && d.payload?.length) h += `\n<span class="pl">      payload: "${esc(prev(d.payload))}"</span>`;
  return h;
}
function render() {
  const f = F(), box = $('plist'); let n = 0, html = '';
  for (const d of pkts) if (pass(d, f)) { n++; html += `<div data-i="${d.i}"${d === sel ? ' class="sel"' : ''}>${line(d, n)}</div>`; }
  box.innerHTML = html || '<div class="dim">  waiting for packets — pick some traffic above</div>';
  box.scrollTop = box.scrollHeight; shown = n; stat(); cmd();
}
function stat() {
  const c = {}; for (const d of pkts) c[d.proto] = (c[d.proto] || 0) + 1;
  $('stat').textContent = `${pkts.length} captured · ${shown} shown` + Object.entries(c).map(([k, v]) => ` · ${k} ${v}`).join('');
}
function cmd() {
  const f = F(); let s = 'sudo python3 sniffer.py';
  if (f.proto) s += ' --proto ' + f.proto; if (f.port) s += ' --port ' + f.port; if (f.host) s += ' --host ' + f.host; if (f.pay) s += ' -p';
  $('cmd').innerHTML = `<b>$</b> ${esc(s)}`;
}

// ---------- inspector ----------
function inspect(d) {
  sel = d;
  if (!d) { $('insp').innerHTML = '<h3>Packet inspector</h3><p class="note">Click a packet to see its headers and bytes.</p>'; return; }
  const n = pkts.filter(x => pass(x, F())).indexOf(d) + 1;
  let h = `<h3>Packet ${n || d.i + 1} · ${d.len} bytes</h3>`;
  for (const l of d.L) h += `<div class="lay" style="--c:${l.c}"><b>${esc(l.name)}</b>${l.f.map(([k, v, a, z]) => `<span data-a="${a}" data-z="${z}"><i>${esc(k)}</i>${esc(v)}</span>`).join('')}</div>`;
  const col = i => d.L.find(l => i >= l.a && i < l.z)?.c || '#8a8a8a';
  let hx = '';
  for (let r = 0; r < d.len; r += 16) {
    hx += r.toString(16).padStart(4, '0') + '  ';
    for (let i = r; i < r + 16; i++) hx += i < d.len ? `<u data-b="${i}" style="--c:${col(i)}">${d.b[i].toString(16).padStart(2, '0')}</u> ` : '   ';
    hx += ' ' + esc([...d.b.slice(r, r + 16)].map(c => c >= 32 && c < 127 ? String.fromCharCode(c) : '.').join('')) + '\n';
  }
  $('insp').innerHTML = h + `<div class="hex">${hx}</div>`;
  for (const el of $('plist').children) el.classList.toggle('sel', +el.dataset.i === d.i);
}
$('insp').addEventListener('mouseover', e => {
  const s = e.target.closest('span[data-a]'); for (const u of $('insp').querySelectorAll('u.hi')) u.classList.remove('hi');
  if (s) for (let i = +s.dataset.a; i < +s.dataset.z; i++) $('insp').querySelector(`u[data-b="${i}"]`)?.classList.add('hi');
});
$('plist').addEventListener('click', e => { const r = e.target.closest('div[data-i]'); if (r) inspect(pkts[+r.dataset.i]); });

// ---------- playback ----------
function add(bytes) {
  const now = performance.now(); if (t0 === null) t0 = now;
  const d = decode(bytes); d.t = (now - t0) / 1000; d.i = pkts.length; pkts.push(d);
  if (pkts.length > 600) { pkts = pkts.slice(-500); pkts.forEach((p, i) => p.i = i); }
  if (pass(d, F())) { if (!sel || sel === pkts[d.i - 1]) inspect(d); }
  render();
}
function play(name) {
  let at = 0;
  for (const [b, gap] of SCEN[name]()) { at += reduce ? 0 : Math.min(gap, 1200) * (name === 'real' ? 1 : 4) + (name === 'real' ? 90 : 0); timers.push(setTimeout(() => add(b), at)); }
}
$('scen').addEventListener('click', e => { const b = e.target.closest('button[data-s]'); if (b) play(b.dataset.s); });
for (const id of ['fproto', 'fport', 'fhost', 'fpay']) $(id).addEventListener('input', () => { render(); if (sel && !pass(sel, F())) inspect(null); });
$('clear').addEventListener('click', () => { timers.forEach(clearTimeout); timers = []; pkts = []; t0 = null; inspect(null); render(); });

inspect(null); render();
// open mid-use: start replaying the real capture when the section first comes into view
const io = new IntersectionObserver(es => { if (es.some(x => x.isIntersecting)) { io.disconnect(); if (!pkts.length) play('real'); } }, {threshold: 0.25});
io.observe($('live'));
self.__live = {decode, SCEN, pkts: () => pkts};
}
