(function() {
  var reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  var fine = matchMedia("(pointer: fine)").matches;
  var clamp = function(v, a, b) {
    return Math.min(b === void 0 ? 1 : b, Math.max(a || 0, v));
  };
  var ease = function(p, a, b) {
    var t = clamp((p - a) / (b - a));
    return t * t * (3 - 2 * t);
  };
  var target = Date.UTC(2027, 0, 4, 18, 0, 0), cEl = document.getElementById("count");
  var cells = {};
  if (cEl) [].forEach.call(cEl.querySelectorAll(".n"), function(n) {
    cells[n.dataset.k] = n;
  });
  function put(k, v) {
    var n = cells[k];
    if (!n) return;
    v = String(v).padStart(2, "0");
    if (n.textContent === v) return;
    var box = n.parentNode;
    if (!n.textContent || n.textContent === "0" || matchMedia("(prefers-reduced-motion: reduce)").matches) {
      n.textContent = v;
      return;
    }
    var nn = document.createElement("i");
    nn.className = "n in";
    nn.dataset.k = k;
    nn.textContent = v;
    box.appendChild(nn);
    n.classList.add("out");
    cells[k] = nn;
    requestAnimationFrame(function() {
      requestAnimationFrame(function() {
        nn.classList.remove("in");
      });
    });
    setTimeout(function() {
      if (n.parentNode) n.parentNode.removeChild(n);
    }, 700);
  }
  function tick() {
    var ms = target - Date.now();
    if (!cEl) return;
    if (ms <= 0) {
      cEl.textContent = "הוובינר מתחיל עכשיו";
      cEl.classList.add("done");
      return;
    }
    put("d", Math.floor(ms / 864e5));
    put("h", Math.floor(ms / 36e5) % 24);
    put("m", Math.floor(ms / 6e4) % 60);
    put("s", Math.floor(ms / 1e3) % 60);
  }
  tick();
  setInterval(tick, 1e3);
  document.querySelectorAll(".box").forEach(function(b) {
    var e1 = document.createElement("i");
    e1.className = "e eb";
    var e2 = document.createElement("i");
    e2.className = "e es";
    b.appendChild(e1);
    b.appendChild(e2);
  });
  var rv = document.querySelectorAll("main section:not(.hero) .box, .cubes li");
  var rt = document.querySelectorAll(".sec-h, .sum, .ag-note, .room-pic, .reg-side>*, details, .foot>*");
  rv.forEach(function(el) {
    el.classList.add("rv");
  });
  rt.forEach(function(el) {
    el.classList.add("rv-t");
  });
  var io = new IntersectionObserver(function(es) {
    es.forEach(function(e) {
      if (!e.isIntersecting) return;
      var sib = Array.prototype.indexOf.call(e.target.parentNode.children, e.target);
      e.target.style.transitionDelay = Math.min(sib, 4) * 0.08 + "s";
      e.target.classList.add("in");
      io.unobserve(e.target);
      setTimeout(function() {
        e.target.style.transitionDelay = "";
      }, 1400);
    });
  }, { rootMargin: "0px 0px -12% 0px" });
  rv.forEach(function(el) {
    io.observe(el);
  });
  rt.forEach(function(el) {
    io.observe(el);
  });
  if (fine && !reduce) document.querySelectorAll(".no-tilt-anywhere").forEach(function(b) {
    var rx0 = getComputedStyle(b).getPropertyValue("--rx"), ry0 = getComputedStyle(b).getPropertyValue("--ry");
    b.addEventListener("pointermove", function(e) {
      var r = b.getBoundingClientRect(), x = (e.clientX - r.left) / r.width - 0.5, y = (e.clientY - r.top) / r.height - 0.5;
      b.style.setProperty("--ry", x * 14 + "deg");
      b.style.setProperty("--rx", -y * 10 + "deg");
      b.style.setProperty("--tz", "30px");
    });
    b.addEventListener("pointerleave", function() {
      b.style.setProperty("--rx", rx0);
      b.style.setProperty("--ry", ry0);
      b.style.setProperty("--tz", "0px");
    });
  });
  var hero = document.querySelector(".hero"), tiles = [].slice.call(document.querySelectorAll(".swarm img"));
  var HOME = [[-0.95, -0.2], [0.95, -0.35], [-1.1, 0.3], [1.05, 0.12], [-0.85, 0.78], [0.95, 0.6], [-0.25, 0.85], [0.35, 0.95]];
  var HOMEM = [[-1, -0.05], [1, 0], [-1, 0.33], [1, 0.38], [-1, 0.72], [1, 0.75], [-0.5, 0.76], [0.5, 0.72]];
  var OUT = [[-2.6, -1.4], [1.6, -2.2], [-2.8, 1.3], [2.2, 1.6], [-0.4, 2.6], [2.6, -0.4], [-1.8, 2.2], [1.2, 2.4]];
  function door() {
    var gl = document.getElementById("gl"), w = gl.clientWidth || innerWidth, h = gl.clientHeight || innerHeight, IMG = 2e3 / 1125, s = w / h, cx, cy;
    if (s > IMG) {
      cx = 1;
      cy = IMG / s;
    } else {
      cx = s / IMG;
      cy = 1;
    }
    var fx = w < 760 ? 0.3 : 0.5, sx = Math.min(1 - cx, Math.max(0, fx - cx / 2)), sy = (1 - cy) * 0.62;
    return { x: (0.272 - sx) / cx * w, y: (1 - (0.46 - sy) / cy) * h, H: 0.6 * h / cy };
  }
  var B = { top: 0, bot: innerHeight };
  function band() {
    var h = document.querySelector(".hero-copy h1"), inf = document.querySelector(".hero-copy .info");
    if (!h || !inf) return;
    if (innerWidth <= 760) {
      var bar = document.querySelector(".bar"), hc = document.querySelector(".hero-copy");
      B = { top: bar.offsetHeight + 6, bot: hc.getBoundingClientRect().top + scrollY - 6 };
      return;
    }
    B = { top: h.getBoundingClientRect().bottom, bot: inf.getBoundingClientRect().top };
    walls();
  }
  var WALLS = [];
  function walls() {
    WALLS = [];
    if (innerWidth < 760) return;
    var st = document.querySelector(".hero .stage");
    if (!st) return;
    var sr = st.getBoundingClientRect();
    [].slice.call(document.querySelectorAll(".hero-copy > *, .hero-copy .who3 > li")).forEach(function(el) {
      var r = el.getBoundingClientRect();
      if (r.width < 4 || r.height < 4) return;
      WALLS.push({ l: r.left - sr.left, t: r.top - sr.top, b: r.bottom - sr.top });
    });
  }
  function wallX(y, half) {
    var m = Infinity;
    for (var j = 0; j < WALLS.length; j++) {
      var w = WALLS[j];
      if (y + half > w.t && y - half < w.b && w.l < m) m = w.l;
    }
    return m;
  }
  var lastFit = -1;
  function fitHall() {
    var gl = document.getElementById("gl"), po = document.querySelector(".poster"), hc = document.querySelector(".hero-copy");
    var hh = innerWidth <= 760 && hc ? Math.round(hc.getBoundingClientRect().top + scrollY + 28) : 0;
    if (hh === lastFit) return;
    lastFit = hh;
    [gl, po].forEach(function(el) {
      if (el) el.style.height = hh ? hh + "px" : "";
    });
    window.dispatchEvent(new Event("resize"));
  }
  function restTop(el) {
    var y = el.getBoundingClientRect().top;
    for (var e = el; e && e !== document.body; e = e.parentElement) {
      var c = getComputedStyle(e);
      if (c.transform !== "none") y -= new DOMMatrix(c.transform).m42 * (e.currentCSSZoom || 1);
      if (c.translate && c.translate !== "none") y -= (parseFloat(c.translate.split(" ")[1]) || 0) * (e.currentCSSZoom || 1);
    }
    return y;
  }
  function fitCopy() {
    var hc = document.querySelector(".hero-copy"), inf = document.querySelector(".hero-copy .info"), bar = document.querySelector(".bar");
    if (!hc || !inf) return;
    hc.style.zoom = "";
    hc.style.paddingTop = "";
    if (innerWidth <= 760) return;
    var P = parseFloat(getComputedStyle(hc).paddingTop) || 0;
    var top = bar ? bar.getBoundingClientRect().bottom + scrollY + 20 : P;
    var end = inf.getBoundingClientRect().bottom + scrollY - hc.getBoundingClientRect().top - scrollY + 22;
    var room = innerHeight - top, need = end - P;
    if (need <= room) {
      var k0 = document.querySelector(".hero-copy .kick");
      if (k0) {
        var d0 = top - scrollY - restTop(k0);
        if (d0 > 0) hc.style.setProperty("padding-top", P + d0 + "px", "important");
      }
      return;
    }
    var z = Math.max(0.72, room / need);
    hc.style.zoom = z;
    hc.style.setProperty("padding-top", top / z + "px", "important");
    var k = document.querySelector(".hero-copy .kick");
    if (k) {
      var d = top - scrollY - restTop(k);
      if (d > 0) hc.style.setProperty("padding-top", top / z + d / z + "px", "important");
    }
  }
  fitCopy();
  setTimeout(fitCopy, 700);
  if (document.fonts) document.fonts.ready.then(fitCopy);
  addEventListener("resize", fitCopy);
  setTimeout(walls, 1300);
  addEventListener("load", walls);
  var D = door();
  addEventListener("resize", function() {
    fitHall();
    D = door();
    band();
  });
  fitHall();
  setTimeout(fitHall, 600);
  if (document.fonts) document.fonts.ready.then(fitHall);
  setTimeout(band, 1200);
  if (document.fonts) document.fonts.ready.then(band);
  function heroProg() {
    return 0;
  }
  var sp = 0, mx = 0, my = 0;
  addEventListener("pointermove", function(e) {
    mx = e.clientX / innerWidth - 0.5;
    my = e.clientY / innerHeight - 0.5;
  }, { passive: true });
  var dock = document.querySelector(".dock"), reg = document.getElementById("register");
  function dockTick() {
    if (!dock) return;
    var r = reg.getBoundingClientRect(), on = scrollY > innerHeight * 0.35 && !(r.top < innerHeight && r.bottom > 0);
    dock.classList.toggle("on", on);
  }
  addEventListener("scroll", dockTick, { passive: true });
  var cubes = [].slice.call(document.querySelectorAll(".cube"));
  (function() {
    var fig = document.querySelector(".room-pic.vit");
    if (!fig) return;
    var v = fig.querySelector("video"), tags = [].slice.call(fig.querySelectorAll(".vit-tags img"));
    var X0 = [135, 245, 360, 475, 585], LIT = [3.25, 5.25, 6.75, 8.75, 10.25], T0 = 2.5, SPD = 3;
    var K = [[0, 1], [4, 1.087], [8, 1.26], [12, 1.5], [15.5, 1.83]];
    var still = matchMedia("(prefers-reduced-motion: reduce)").matches;
    var geo = null, mt = 0;
    function sc(t) {
      for (var i = 1; i < K.length; i++) if (t <= K[i][0]) return K[i - 1][1] + (K[i][1] - K[i - 1][1]) * (t - K[i - 1][0]) / (K[i][0] - K[i - 1][0]);
      return K[K.length - 1][1];
    }
    function measure() {
      var fr = fig.getBoundingClientRect(), vr = v.getBoundingClientRect();
      var op = getComputedStyle(v).objectPosition.split(" ").map(function(q2) {
        return parseFloat(q2) / 100;
      });
      var k = Math.max(vr.width / 720, vr.height / 1280);
      geo = { w: fr.width, k, ox: vr.left - fr.left + (vr.width - 720 * k) * op[0], oy: vr.top - fr.top + (vr.height - 1280 * k) * op[1], pad: tags[0].offsetWidth / 2 + 6 };
    }
    function place() {
      if (!geo) measure();
      var t = still ? 11 : T0 + mt * SPD, s = still ? 1 : sc(t), g = geo;
      tags.forEach(function(el, i) {
        var x = Math.min(g.w - g.pad, Math.max(g.pad, g.ox + (360 + (X0[i] - 360) * s) * g.k)), y = g.oy + (705 - 58 * s) * g.k;
        el.style.translate = "calc(" + Math.round(x * 2) / 2 + "px - 50%) calc(" + Math.round(y * 2) / 2 + "px - 50%)";
        el.classList.toggle("on", still || t >= LIT[i]);
      });
    }
    var END = (LIT[LIT.length - 1] + 0.4 - T0) / SPD, HOLD = 1200, holding = false, vis = false;
    new IntersectionObserver(function(es) {
      vis = es[0].isIntersecting;
      if (vis) v.preload = "auto";
    }, { rootMargin: "600px 0px" }).observe(fig);
    function tick2(now, meta) {
      mt = meta ? meta.mediaTime : v.currentTime;
      place();
      if (!still && !holding && mt >= END) {
        holding = true;
        v.pause();
        setTimeout(function() {
          holding = false;
          v.currentTime = 0;
          if (vis) v.play().catch(function() {
          });
        }, HOLD);
        return;
      }
      if (!v.paused) next();
    }
    var rvfc = "requestVideoFrameCallback" in HTMLVideoElement.prototype;
    function next() {
      if (rvfc) v.requestVideoFrameCallback(tick2);
      else requestAnimationFrame(function() {
        tick2();
      });
    }
    v.addEventListener("play", next);
    v.addEventListener("seeked", function() {
      mt = v.currentTime;
      place();
    });
    v.addEventListener("loadedmetadata", function() {
      measure();
      place();
    });
    addEventListener("resize", function() {
      measure();
      place();
    });
    place();
  })();
  var pics = [].slice.call(document.querySelectorAll(".room-pic video"));
  var boxes = [];
  var seals = [];
  var vio = new IntersectionObserver(function(es) {
    es.forEach(function(e) {
      var v = e.target;
      if (e.isIntersecting && !reduce) {
        v.preload = "auto";
        v.play().catch(function() {
        });
      } else v.pause();
    });
  }, { threshold: 0.25 });
  pics.concat(seals).forEach(function(v) {
    vio.observe(v);
  });
  function frame(now) {
    var t = now / 1e3;
    sp += (heroProg() - sp) * 0.12;
    var small = innerWidth < 760, size = small ? Math.max(28, Math.min(36, (B.bot - B.top) / 3.8)) : 64;
    var hideAll = small && B.bot - B.top < 80;
    var P = [];
    tiles.forEach(function(el, i) {
      var k = reduce ? 0 : ease(sp, 0.08 + i * 0.03, 0.55 + i * 0.03);
      var H0 = small ? HOMEM[i] : HOME[i];
      var hx = H0[0] * D.H * (small ? 0.42 : 0.36), hy = H0[1] * D.H * 0.5;
      if (small) {
        var lo = B.top + size * 0.65, hi = B.bot - size * 0.65, f = (H0[1] + 0.1) / 0.85;
        hy = (hi > lo ? lo + (hi - lo) * f : (lo + hi) / 2) - D.y;
        hx = H0[0] * (innerWidth / 2 - size * 0.8) + (innerWidth / 2 - D.x);
      }
      var ox = OUT[i][0] * D.H * 0.6, oy = OUT[i][1] * D.H * 0.45;
      var bob = reduce ? 0 : Math.sin(t * 1.1 + i * 1.7) * 7;
      var dx2 = 0, dy2 = 0;
      if (small && !reduce) {
        dx2 = Math.sin(t * 0.55 + i * 2.3) * 9;
        dy2 = Math.cos(t * 0.8 + i * 1.3) * 5;
      }
      var x = D.x + hx + (ox - hx) * k - mx * 18 * (1 + i * 0.2) + dx2, y = D.y + hy + (oy - hy) * k + bob + dy2 - my * 12;
      if (k < 0.05) x = Math.min(innerWidth - size * 0.6, Math.max(size * 0.6, x));
      P.push({ x, y, k });
    });
    var gap = size * 1.12;
    for (var it = 0; it < 6; it++) {
      P.forEach(function(q2) {
        q2.x = Math.min(q2.x, wallX(q2.y, size / 2) - size / 2);
      });
      for (var a = 0; a < P.length; a++) for (var b2 = a + 1; b2 < P.length; b2++) {
        var dx = P[b2].x - P[a].x, dy = P[b2].y - P[a].y, d = Math.sqrt(dx * dx + dy * dy) || 0.01;
        if (d < gap) {
          var push = (gap - d) / 2, ux = dx / d, uy = dy / d;
          P[a].x -= ux * push;
          P[a].y -= uy * push;
          P[b2].x += ux * push;
          P[b2].y += uy * push;
        }
      }
    }
    tiles.forEach(function(el, i) {
      var x = P[i].x, y = P[i].y, k = P[i].k;
      x = Math.min(innerWidth - size * 0.6, Math.max(size * 0.6, x));
      x = Math.min(x, wallX(y, size / 2) - size / 2);
      var sc = 1 + k * 1.8, rot = Math.sin(t * 0.6 + i) * 10 + mx * 24;
      el.style.setProperty("--s", size + "px");
      el.style.transform = "translate3d(" + (x - size / 2) + "px," + (y - size / 2) + "px,0) scale(" + sc + ")";
      el.style.opacity = hideAll ? "0" : String(1 - ease(sp, 0.42 + i * 0.03, 0.62 + i * 0.03));
    });
    var vh = innerHeight;
    cubes.forEach(function(c, i) {
      var r = c.getBoundingClientRect();
      if (r.bottom < -50 || r.top > vh + 50) return;
      var a2 = reduce ? 20 : r.top / vh * 140 + t * 14 + i * 30;
      c.style.setProperty("--a", a2 + "deg");
      c.style.transform = "rotateX(-14deg) rotateY(" + a2 + "deg) translateY(" + (reduce ? 0 : Math.sin(t * 1.2 + i) * 8) + "px)";
    });
    pics.forEach(function(p) {
      var r = p.parentNode.getBoundingClientRect();
      if (r.bottom < 0 || r.top > vh) return;
      p.style.setProperty("--py", (reduce ? -8 : -16 + r.top / vh * 10) + "%");
    });
    if (!reduce) boxes.forEach(function(b) {
      if (!b.classList.contains("in")) return;
      var r = b.getBoundingClientRect();
      if (r.bottom < 0 || r.top > vh) return;
      var c = (r.top + r.height / 2) / vh - 0.5;
      b.style.setProperty("--sx", (c * 14).toFixed(2) + "deg");
      b.style.setProperty("--sy", (c * -6).toFixed(2) + "deg");
      if (!b._st) {
        b._st = 1;
        setTimeout(function() {
          b.classList.add("settled");
        }, 1300);
      }
    });
    requestAnimationFrame(frame);
  }
  requestAnimationFrame(frame);
  requestAnimationFrame(function() {
    document.documentElement.classList.add("ready");
  });
  var ENDPOINT = "https://script.google.com/macros/s/AKfycbylWoABtP_AVX_ETO1_VPiw9kUMmAWTj-R9l3GV4sSHXBWJdOdeoNS1XZedlbkUMqI8dA/exec";
  var q = new URLSearchParams(location.search), src = q.get("src") || q.get("source") || q.get("utm_source") || document.documentElement.getAttribute("data-src") || "";
  var COMMUNITIES = { "ai-finance": "AI Finance", "aifinance": "AI Finance", "legal-mind": "Legal Mind", "legalmind": "Legal Mind", "up-security": "UP Security", "upsecurity": "UP Security" };
  var known = COMMUNITIES[src.toLowerCase()] || "";
  var form = document.getElementById("form"), msg = document.getElementById("msg");
  if (known) document.body.classList.add("is-src");
  var KEY = "webinar-form";
  try {
    var saved = JSON.parse(localStorage.getItem(KEY) || "null");
    if (saved) Object.keys(saved).forEach(function(k) {
      var f = form.elements[k];
      if (!f) return;
      if (f.type === "checkbox") f.checked = saved[k];
      else f.value = saved[k];
    });
  } catch (e) {
  }
  function data() {
    var o = {};
    [].forEach.call(form.elements, function(f) {
      if (!f.name) return;
      o[f.name] = f.type === "checkbox" ? f.checked : f.value.trim();
    });
    return o;
  }
  form.addEventListener("input", function() {
    try {
      localStorage.setItem(KEY, JSON.stringify(data()));
    } catch (e) {
    }
  });
  (function() {
    var lv = document.querySelector("#lock video"), lt = document.getElementById("lock-t"), lp = document.getElementById("lock-p"), fig = document.getElementById("lock");
    if (!lv) return;
    var RED = 0.5, done = false;
    function state() {
      var d = data(), need = ["name", "email", "company", "role"];
      if (!known) need.push("community");
      var ok = need.filter(function(k) {
        return k === "email" ? /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(d.email || "") : !!d[k];
      }).length;
      return { ok, all: need.length };
    }
    function show() {
      var s = state(), left = s.all - s.ok;
      lp.style.width = Math.round(100 * s.ok / s.all) + "%";
      if (left === 0) {
        lt.textContent = "כל הפרטים מלאים והחותם נעול. נשאר ללחוץ על השליחה";
        fig.classList.add("done");
        if (!done) {
          done = true;
          try {
            lv.currentTime = RED;
            lv.play().catch(function() {
            });
          } catch (e) {
          }
        }
      } else {
        lt.textContent = left === 1 ? "עוד פרט חובה אחד והחותם ננעל" : "עוד " + left + " פרטי חובה והחותם ננעל";
        fig.classList.remove("done");
        if (done) {
          done = false;
        }
        lv.pause();
        try {
          lv.currentTime = RED * s.ok / s.all;
        } catch (e) {
        }
      }
    }
    lv.addEventListener("timeupdate", function() {
      if (done && lv.currentTime >= lv.duration - 0.05) lv.pause();
    });
    form.addEventListener("input", show);
    form.addEventListener("change", show);
    lv.addEventListener("loadeddata", show);
    show();
  })();
  function payload(d) {
    var yes = function(v) { return v ? "כן" : "לא"; };
    return {
      fullName: d.name, email: d.email, phone: d.phone, company: d.company, role: d.role,
      field: "", community: known || d.community, interest: d.interest, website: d.website,
      privacyConsent: "יידוע בלבד",
      updatesAiFinance: yes(d.opt_aifinance), updatesLegalMind: yes(d.opt_legalmind),
      updatesUpSecurity: yes(d.opt_upsecurity), updatesConsent: yes(d.opt_aifinance),
      source: d.src
    };
  }
  form.addEventListener("submit", function(e) {
    e.preventDefault();
    msg.className = "msg";
    msg.textContent = "";
    var d = data(), need = ["name", "email", "company", "role"];
    if (!known) need.push("community");
    var bad = need.filter(function(k) {
      return !d[k];
    });
    if (d.email && !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(d.email)) bad.push("email");
    if (bad.length) {
      msg.className = "msg err";
      msg.textContent = "חסרים פרטים חובה. השדות המסומנים בכוכבית חייבים להיות מלאים.";
      form.elements[bad[0]].focus();
      return;
    }
    if (d.website) return;
    d.src = src || "direct";
    var btn = form.querySelector("button span"), old = btn.textContent;
    if (!ENDPOINT) {
      msg.className = "msg err";
      msg.textContent = "הטופס עדיין לא חובר למערכת הרישום. הפרטים שמילאתם נשמרו בדף, נסו שוב מאוחר יותר.";
      return;
    }
    btn.textContent = "שולחים...";
    fetch(ENDPOINT, { method: "POST", headers: { "Content-Type": "text/plain;charset=utf-8" }, body: JSON.stringify(payload(d)) }).then(function(r) {
      return r.json();
    }).then(function(r) {
      if (!r || r.ok !== true) throw 0;
      localStorage.removeItem(KEY);
      form.reset();
      msg.className = "msg ok";
      msg.textContent = "תודה, קיבלנו את בקשת ההרשמה. אחרי האישור נשלח אליכם מייל עם הקישור לגוגל מיט. לא קיבלתם? כדאי לבדוק גם בתיקיית הספאם.";
    }).catch(function() {
      msg.className = "msg err";
      msg.textContent = "לא הצלחנו לשלוח את הבקשה. הפרטים שמילאתם נשמרו, בדקו אותם ונסו שוב.";
    }).then(function() {
      btn.textContent = old;
    });
  });
})();
(function() {
  var sp = document.querySelector(".setpic");
  if (!sp || !("IntersectionObserver" in window)) {
    if (sp) sp.classList.add("go");
    return;
  }
  new IntersectionObserver(function(es, o) {
    es.forEach(function(e) {
      if (e.isIntersecting) {
        sp.classList.add("go");
        o.disconnect();
      }
    });
  }, { threshold: 0.45 }).observe(sp);
})();
(function() {
  var ds = [].slice.call(document.querySelectorAll(".faq details"));
  ds.forEach(function(d) {
    d.addEventListener("toggle", function() {
      if (d.open) ds.forEach(function(o) {
        if (o !== d) o.open = false;
      });
    });
  });
})();
(function() {
  var s = document.querySelector(".kick>span");
  if (!s) return;
  function fit() {
    if (innerWidth < 761) {
      s.style.removeProperty("font-size");
      return;
    }
    var f = Math.min(28, Math.max(20, innerWidth * 0.017));
    s.style.setProperty("font-size", f + "px", "important");
    while (s.scrollWidth > s.clientWidth + 1 && f > 12) {
      f -= 0.5;
      s.style.setProperty("font-size", f + "px", "important");
    }
  }
  fit();
  addEventListener("resize", fit);
  if (document.fonts) document.fonts.ready.then(fit);
})();
