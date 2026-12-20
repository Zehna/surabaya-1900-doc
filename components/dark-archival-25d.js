/**
 * Dark Archival 2.5D Parallax Helpers (Mode B — Native HyperFrames + GSAP)
 * All motion is 100% deterministic & seek-safe (zero requestAnimationFrame,
 * zero Math.random(), zero idle sine wobble).
 */
(function () {
  function seeded(seed) {
    let s = seed % 2147483647;
    if (s <= 0) s += 2147483646;
    return function () {
      s = (s * 16807) % 2147483647;
      return (s - 1) / 2147483646;
    };
  }

  /**
   * Drifts seamless fog plates horizontally along a clear camera current vector
   * (no idle wobble; continuous directional atmospheric flow!).
   */
  function fogDrift(tl, selector, start, dur, opts) {
    const o = Object.assign({ x0: -180, x1: 60, y0: 0, y1: -14, op0: 0.18, op1: 0.28 }, opts || {});
    tl.fromTo(
      selector,
      { x: o.x0, y: o.y0, opacity: o.op0 },
      { x: o.x1, y: o.y1, opacity: o.op1, duration: dur, ease: "none" },
      start
    );
  }

  /**
   * Populates deterministic translucent dust motes drifting steadily upward-left
   * inside a container element, synced purely to GSAP timeline time.
   */
  function mountDustMotes(tl, containerId, start, dur, count, seed) {
    const host = document.getElementById(containerId);
    if (!host) return;
    host.innerHTML = "";
    const rng = seeded(seed || 1908);
    const n = count || 18;
    for (let i = 0; i < n; i++) {
      const m = document.createElement("div");
      m.className = "da25d-mote";
      const sz = Math.round(3 + rng() * 7);
      const lx = Math.round(60 + rng() * 1800);
      const ly = Math.round(120 + rng() * 880);
      const op = (0.18 + rng() * 0.42).toFixed(2);
      m.style.width = sz + "px";
      m.style.height = sz + "px";
      m.style.left = lx + "px";
      m.style.top = ly + "px";
      m.style.opacity = op;
      host.appendChild(m);
      const dx = -24 - rng() * 96;
      const dy = -28 - rng() * 110;
      tl.fromTo(
        m,
        { x: 0, y: 0, opacity: Number(op) * 0.4 },
        { x: dx, y: dy, opacity: Number(op), duration: dur, ease: "none" },
        start
      );
    }
  }

  /**
   * Optical reveal for cracked-glass archival edge overlay on tense story beats.
   */
  function glassReveal(tl, selector, start, dur, targetOpacity) {
    tl.fromTo(
      selector,
      { opacity: 0, scale: 1.03 },
      { opacity: targetOpacity == null ? 0.52 : targetOpacity, scale: 1.0, duration: dur || 1.2, ease: "power3.out" },
      start
    );
  }

  /**
   * Smooth parallax push on a DOM foreground/midground plane (e.g. MultiPlaneCameraRig).
   */
  function rigParallax(tl, selector, start, dur, opts) {
    const o = Object.assign({ x0: 0, x1: -28, y0: 0, y1: -8, s0: 1.0, s1: 1.04 }, opts || {});
    tl.fromTo(
      selector,
      { x: o.x0, y: o.y0, scale: o.s0 },
      { x: o.x1, y: o.y1, scale: o.s1, duration: dur, ease: "none" },
      start
    );
  }

  /**
   * Subtle optical rack-focus pull on an overlay/title/card element (filter blur -> sharp).
   */
  function rackFocusIn(tl, selector, start, dur, fromBlur) {
    tl.fromTo(
      selector,
      { opacity: 0, filter: "blur(" + (fromBlur || 10) + "px)", scale: 1.04 },
      { opacity: 1, filter: "blur(0px)", scale: 1.0, duration: dur || 0.75, ease: "power3.out" },
      start
    );
  }

  window.DarkArchival = {
    fogDrift,
    mountDustMotes,
    glassReveal,
    rigParallax,
    rackFocusIn,
  };
})();
