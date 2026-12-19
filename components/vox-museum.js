/* ============================================================================
   vox-museum-doc-studio — Deterministic Seek-Safe GSAP Motion Library
   Pure functions only: zero Date.now(), zero unseeded Math.random(), zero timers.
   ============================================================================ */

(function (global) {
  "use strict";

  // 12fps quantized tactile collage easing (Vox signature: elements snap at 12fps, camera glides smoothly at 30fps)
  function stepEase(baseEase, durationSec, fps) {
    fps = fps || 12;
    const easeFn =
      typeof baseEase === "function"
        ? baseEase
        : gsap.parseEase(baseEase || "power2.out");
    const steps = Math.max(1, Math.round((durationSec || 0.4) * fps));
    return function (p) {
      if (p <= 0) return 0;
      if (p >= 1) return 1;
      return easeFn(Math.floor(p * steps) / steps);
    };
  }

  // Deterministic PRNG (Mulberry32)
  function mulberry32(seed) {
    let a = seed >>> 0;
    return function () {
      a |= 0;
      a = (a + 0x6d2b79f5) | 0;
      let t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  // Highlighter L->R sweep (.hl-sweep)
  function hlSweep(tl, selector, at, dur) {
    dur = dur || 0.42;
    return tl.fromTo(
      selector,
      { backgroundSize: "0% 100%" },
      { backgroundSize: "100% 100%", duration: dur, ease: stepEase("power2.out", dur, 14) },
      at
    );
  }

  // Hand-drawn SVG stroke draw-on (RoughMarkerHighlight circle / underline / arrow)
  function drawStroke(tl, selector, at, dur) {
    dur = dur || 0.45;
    const els = gsap.utils.toArray(selector);
    els.forEach(function (el) {
      if (typeof el.getTotalLength === "function") {
        const len = el.getTotalLength();
        gsap.set(el, { strokeDasharray: len, strokeDashoffset: len });
        tl.fromTo(
          el,
          { strokeDashoffset: len },
          { strokeDashoffset: 0, duration: dur, ease: stepEase("power2.out", dur, 14) },
          at
        );
      }
    });
  }

  // Archival photo / polaroid / placard slam-in (12fps tactile pop + settle)
  function collagePop(tl, selector, at, opts) {
    opts = opts || {};
    const fromY = opts.y != null ? opts.y : 42;
    const fromRot = opts.fromRot != null ? opts.fromRot : (opts.rot || 0) - 3;
    const toRot = opts.rot != null ? opts.rot : 0;
    const dur = opts.dur || 0.38;
    const s0 = opts.scale != null ? opts.scale : 1.09;
    return tl.fromTo(
      selector,
      { opacity: 0, y: fromY, rotation: fromRot, scale: s0 },
      { opacity: 1, y: 0, rotation: toRot, scale: 1, duration: dur, ease: stepEase("back.out(1.45)", dur, 12) },
      at
    );
  }

  // MuseumSpotlightFrame pendulum swing settle (spring-damped harmonic decay, finite!)
  function frameSwing(tl, selector, at, startAngle, settleAngle) {
    startAngle = startAngle != null ? startAngle : -5.5;
    settleAngle = settleAngle != null ? settleAngle : 0;
    tl.fromTo(
      selector,
      { opacity: 0, y: -58, rotation: startAngle, scale: 0.94, transformOrigin: "50% 0%" },
      { opacity: 1, y: 0, rotation: -startAngle * 0.34, scale: 1, duration: 0.42, ease: "power3.out" },
      at
    );
    tl.to(selector, { rotation: startAngle * 0.14, duration: 0.32, ease: "power2.inOut" }, at + 0.42);
    tl.to(selector, { rotation: settleAngle, duration: 0.44, ease: "power3.out" }, at + 0.74);
  }

  // ArchivalCorrectionStamp slap with dust shockwave
  function stampSlap(tl, selector, at, toRot) {
    toRot = toRot != null ? toRot : -4;
    return tl.fromTo(
      selector,
      { opacity: 0, scale: 2.05, rotation: toRot - 8 },
      { opacity: 1, scale: 1, rotation: toRot, duration: 0.24, ease: "power4.in" },
      at
    ).to(
      selector,
      { scale: 1.03, duration: 0.08, ease: "power2.out" },
      at + 0.24
    ).to(
      selector,
      { scale: 1, duration: 0.14, ease: "power2.out" },
      at + 0.32
    );
  }

  // Red underline bar scaleX reveal
  function redBarReveal(tl, selector, at, dur) {
    dur = dur || 0.38;
    return tl.fromTo(
      selector,
      { scaleX: 0, transformOrigin: "left center" },
      { scaleX: 1, duration: dur, ease: "power3.out" },
      at
    );
  }

  // Deterministic counter tween (text formatted with Indonesian dot separator)
  function countTo(tl, selector, fromVal, toVal, at, dur, suffix, prefix) {
    const el = document.querySelector(selector);
    if (!el) return;
    suffix = suffix || "";
    prefix = prefix || "";
    const obj = { v: fromVal };
    const fmt = function (n) {
      return prefix + Math.round(n).toString().replace(/\B(?=(\d{3})+(?!\d))/g, ".") + suffix;
    };
    el.textContent = fmt(fromVal);
    return tl.to(
      obj,
      {
        v: toVal,
        duration: dur || 1.1,
        ease: "power3.out",
        onUpdate: function () {
          el.textContent = fmt(obj.v);
        },
      },
      at
    );
  }

  // Smooth camera plate drift (30fps intent, NOT idle wobble)
  function plateDrift(tl, selector, startAt, dur, opts) {
    opts = opts || {};
    return tl.fromTo(
      selector,
      { scale: opts.s0 != null ? opts.s0 : 1.0, x: opts.x0 || 0, y: opts.y0 || 0 },
      {
        scale: opts.s1 != null ? opts.s1 : 1.055,
        x: opts.x1 != null ? opts.x1 : 0,
        y: opts.y1 != null ? opts.y1 : 0,
        duration: dur,
        ease: opts.ease || "none",
      },
      startAt
    );
  }

  // Cross-clip velocity exit/entry inside a chapter (cut-the-curve, LEFT default current)
  function cutSlideOut(tl, selector, at, dx, dur) {
    dx = dx != null ? dx : -180;
    dur = dur || 0.28;
    tl.to(selector, { x: dx, duration: dur, ease: "power4.in" }, at);
    tl.to(selector, { opacity: 0, duration: dur * 0.65, ease: "none" }, at + dur * 0.25);
  }

  function cutSlideIn(tl, selector, at, dx, dur) {
    dx = dx != null ? dx : 180;
    dur = dur || 0.34;
    tl.fromTo(
      selector,
      { x: dx, opacity: 0.32 },
      { x: 0, opacity: 1, duration: dur, ease: "power4.out" },
      at
    );
  }

  // Word-by-word caption rail driver (hard cuts, never muddy crossfades)
  function mountCaptions(tl, containerId, cues) {
    const el = document.getElementById(containerId);
    if (!el || !cues || !cues.length) return;
    el.style.opacity = "0";
    cues.forEach(function (c) {
      tl.call(
        function () {
          el.innerHTML = c.html;
          el.style.opacity = "1";
        },
        [],
        c.s
      );
      tl.set(el, { opacity: 1 }, c.s);
      tl.set(el, { opacity: 0 }, c.e);
    });
  }

  // CloudMapReveal helper: part left/right cloud layers & reveal 3D tilted map
  function cloudReveal(tl, mapSel, cloudLeftSel, cloudRightSel, at, dur) {
    dur = dur || 1.25;
    tl.fromTo(
      mapSel,
      { scale: 1.18, opacity: 0.85 },
      { scale: 1.0, opacity: 1, duration: dur, ease: "power3.out" },
      at
    );
    if (cloudLeftSel) {
      tl.fromTo(
        cloudLeftSel,
        { x: 0, opacity: 0.92 },
        { x: -1150, opacity: 0, duration: dur * 1.1, ease: "power2.inOut" },
        at
      );
    }
    if (cloudRightSel) {
      tl.fromTo(
        cloudRightSel,
        { x: 0, opacity: 0.92 },
        { x: 1150, opacity: 0, duration: dur * 1.1, ease: "power2.inOut" },
        at
      );
    }
  }

  global.VoxMuseum = {
    stepEase: stepEase,
    mulberry32: mulberry32,
    hlSweep: hlSweep,
    drawStroke: drawStroke,
    collagePop: collagePop,
    frameSwing: frameSwing,
    stampSlap: stampSlap,
    redBarReveal: redBarReveal,
    countTo: countTo,
    plateDrift: plateDrift,
    cutSlideOut: cutSlideOut,
    cutSlideIn: cutSlideIn,
    mountCaptions: mountCaptions,
    cloudReveal: cloudReveal,
  };
})(window);
