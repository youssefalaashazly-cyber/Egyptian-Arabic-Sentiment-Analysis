// وش 3D مودرن (Three.js): راس ناعم لامع بشاشة زجاجية، عيون وبقّ بيتنوّروا بلون النتيجة.
// الاستخدام من script.js:  Face3D.thinking(true)  |  Face3D.set(scores)  |  Face3D.reset()
// scores = { Positive: 0.7, Neutral: 0.2, Negative: 0.1 }
(function () {
  const stage = document.getElementById("face3d");
  if (!stage) return;
  // ---------- الستايلات: neon | clay | chrome | led ----------
  // الاختيار: <div id="face3d" data-style="clay"></div>  أو  window.FACE3D_STYLE = "chrome"
  const THEMES = {
    neon: { // نيون زجاجي: شاشة غامقة وعيون كبسولة منوّرة
      bg: "radial-gradient(ellipse at 50% 60%, rgba(var(--glow), 0.16), transparent 62%), #090d18", border: "#1a2138",
      hemi: 0.55, head: { color: 0x10162b, rough: 0.22, metal: 0.4, clear: 1, clearRough: 0.08 }, emissive: 0.035,
      visor: ["rgba(4,7,16,0.97)", "rgba(9,14,30,0.97)"], visorRim: 0.28, eye: "pill", ink: null, blush: false, glow: true, dots: false,
      colors: ["#34e0a1", "#7fb2ff", "#ff6b81"], orbit: true, pods: true, rim: true,
    },
    pro: { // نيون برو: لمعة زجاج أوضح وعيون بلمعة وعمق أكتر
      bg: "radial-gradient(ellipse at 50% 60%, rgba(var(--glow), 0.18), transparent 62%), #080c17", border: "#1b2340",
      hemi: 0.6, head: { color: 0x0c1124, rough: 0.14, metal: 0.5, clear: 1, clearRough: 0.04 }, emissive: 0.03,
      visor: ["rgba(3,6,14,0.95)", "rgba(10,16,34,0.95)"], visorRim: 0.42, gloss: 0.17, eye: "pill", eyeHL: true, eyeH: 1.06, ink: null, blush: false, glow: true, dots: false,
      colors: ["#2bf0a0", "#78aaff", "#ff5f7e"], orbit: true, pods: true, rim: true,
    },
    aurora: { // أورورا: ضوء ملوّن بيتحرك ببطء جوه الشاشة
      bg: "radial-gradient(ellipse at 50% 60%, rgba(var(--glow), 0.2), transparent 62%), #070a16", border: "#1c2444",
      hemi: 0.55, head: { color: 0x0e1328, rough: 0.2, metal: 0.45, clear: 1, clearRough: 0.06 }, emissive: 0.035,
      visor: ["rgba(5,8,20,0.88)", "rgba(8,12,30,0.9)"], visorRim: 0.5, gloss: 0.12, aurora: true, eye: "pill", eyeHL: true, ink: null, blush: false, glow: true, dots: false,
      colors: ["#34e0a1", "#7fb2ff", "#ff6b81"], orbit: true, pods: true, rim: true,
    },
    hud: { // HUD: شبكة وأقواس زوايا وخطوط مسح، شكل تقني ذكي
      bg: "radial-gradient(ellipse at 50% 60%, rgba(var(--glow), 0.16), transparent 62%), #060a14", border: "#18233d",
      hemi: 0.5, head: { color: 0x121a30, rough: 0.28, metal: 0.65, clear: 0.8, clearRough: 0.1 }, emissive: 0.03,
      visor: ["rgba(3,7,16,0.96)", "rgba(7,13,28,0.96)"], visorRim: 0.55, gloss: 0.08, grid: true, brackets: true, scan: true,
      eye: "pill", eyeGap: 112, eyeW: 0.86, eyeH: 1.02, ink: null, blush: false, glow: true, dots: false,
      colors: ["#2bffb0", "#2fd4ff", "#ff4d6d"], orbit: true, pods: true, rim: true,
    },
    frost: { // زجاج مثلّج: شاشة فاتحة شفافة وعيون أكبر وأنعم
      bg: "radial-gradient(ellipse at 50% 60%, rgba(var(--glow), 0.2), transparent 62%), #0d1326", border: "#26305a",
      hemi: 0.7, head: { color: 0x1a2240, rough: 0.12, metal: 0.35, clear: 1, clearRough: 0.03 }, emissive: 0.04,
      visor: ["rgba(70,92,150,0.42)", "rgba(24,34,72,0.62)"], visorRim: 0.75, gloss: 0.24, eye: "pill", eyeHL: true, eyeW: 1.16, eyeGap: 100, ink: null, blush: false, glow: true, dots: false,
      colors: ["#4af0b4", "#8fbcff", "#ff7d93"], orbit: false, pods: true, rim: true,
    },
    pure: { // بيور: أسود لامع من غير شاشة، العيون والبقّ بس طايرين على الراس
      bg: "radial-gradient(ellipse at 50% 60%, rgba(var(--glow), 0.14), transparent 60%), #05070e", border: "#141a30",
      hemi: 0.45, head: { color: 0x07080f, rough: 0.12, metal: 0.3, clear: 1, clearRough: 0.02 }, emissive: 0.02,
      visor: null, visorRim: 0, gloss: 0, noBead: true, noFloor: true, eye: "pill", eyeHL: true, eyeW: 1.1, ink: null, blush: false, glow: true, dots: false,
      colors: ["#34e0a1", "#7fb2ff", "#ff6b81"], orbit: true, pods: false, rim: true,
    },
    pureGloss: { // بيور جلوسي: راس زجاجي أعمق وحافة نور أقوى
      bg: "radial-gradient(ellipse at 50% 60%, rgba(var(--glow), 0.14), transparent 60%), #05070e", border: "#141a30", hemi: 0.45, emissive: 0.02,
      head: { color: 0x05060c, rough: 0.04, metal: 0.55, clear: 1, clearRough: 0.01 }, visor: null, visorRim: 0, gloss: 0, noBead: true, noFloor: true, ink: null, blush: false, glow: true, dots: false, colors: ["#34e0a1", "#7fb2ff", "#ff6b81"], pods: false, rim: true, eye: "pill", eyeHL: true, rimOp: 0.26, eyeW: 1.1, orbit: true,
    },
    pureBloom: { // بيور بلوم: توهّج أنعم وأوسع وعيون أكبر
      bg: "radial-gradient(ellipse at 50% 60%, rgba(var(--glow), 0.14), transparent 60%), #05070e", border: "#141a30", hemi: 0.45, emissive: 0.02,
      head: { color: 0x07080f, rough: 0.12, metal: 0.3, clear: 1, clearRough: 0.02 }, visor: null, visorRim: 0, gloss: 0, noBead: true, noFloor: true, ink: null, blush: false, glow: true, dots: false, colors: ["#34e0a1", "#7fb2ff", "#ff6b81"], pods: false, rim: true, eye: "pill", eyeHL: true, bloom: 1.7, eyeW: 1.22, mouthW: 13, orbit: true,
    },
    pureRings: { // بيور حلقتين: حلقتين رفيعتين بدون نقط
      bg: "radial-gradient(ellipse at 50% 60%, rgba(var(--glow), 0.14), transparent 60%), #05070e", border: "#141a30", hemi: 0.45, emissive: 0.02,
      head: { color: 0x07080f, rough: 0.12, metal: 0.3, clear: 1, clearRough: 0.02 }, visor: null, visorRim: 0, gloss: 0, noBead: true, noFloor: true, ink: null, blush: false, glow: true, dots: false, colors: ["#34e0a1", "#7fb2ff", "#ff6b81"], pods: false, rim: true, eye: "pill", eyeHL: true, eyeW: 1.1, orbit: true, orbit2: true,
    },
    pureSlim: { // بيور نحيف: عيون رفيعة طويلة وبقّ رفيع، شكل أرقى
      bg: "radial-gradient(ellipse at 50% 60%, rgba(var(--glow), 0.14), transparent 60%), #05070e", border: "#141a30", hemi: 0.45, emissive: 0.02,
      head: { color: 0x07080f, rough: 0.1, metal: 0.35, clear: 1, clearRough: 0.02 }, visor: null, visorRim: 0, gloss: 0, noBead: true, noFloor: true, ink: null, blush: false, glow: true, dots: false, colors: ["#34e0a1", "#7fb2ff", "#ff6b81"], pods: false, rim: true, eye: "pill", eyeHL: true, eyeW: 0.76, eyeH: 1.2, eyeGap: 96, mouthW: 8, orbit: true,
    },
    pureBrows: { // بيور معبّر: حواجب رفيعة بتتحرك مع المشاعر
      bg: "radial-gradient(ellipse at 50% 60%, rgba(var(--glow), 0.14), transparent 60%), #05070e", border: "#141a30", hemi: 0.45, emissive: 0.02,
      head: { color: 0x07080f, rough: 0.12, metal: 0.3, clear: 1, clearRough: 0.02 }, visor: null, visorRim: 0, gloss: 0, noBead: true, noFloor: true, ink: null, blush: false, glow: true, dots: false, colors: ["#34e0a1", "#7fb2ff", "#ff6b81"], pods: false, rim: true, eye: "pill", eyeHL: true, eyeW: 1.0, brows: true, orbit: true,
    },
    pureSaturn: { // بيور زحل: حلقة عريضة بخطوط زي زحل
      bg: "radial-gradient(ellipse at 50% 60%, rgba(var(--glow), 0.14), transparent 60%), #05070e", border: "#141a30", hemi: 0.45, emissive: 0.02,
      head: { color: 0x07080f, rough: 0.1, metal: 0.3, clear: 1, clearRough: 0.02 },
      visor: null, visorRim: 0, gloss: 0, noBead: true, noFloor: true, ink: null, blush: false, glow: true, dots: false,
      colors: ["#34e0a1", "#7fb2ff", "#ff6b81"], pods: false, rim: true, eye: "pill", eyeHL: true, eyeW: 1.1, orbit: false, saturn: true, camScale: 1.2,
    },
    pureFx: { // جلوسي FX: الحلقة والوش بيتفاعلوا مع كل حاجة
      bg: "radial-gradient(ellipse at 50% 60%, rgba(var(--glow), 0.16), transparent 60%), #05070e", border: "#141a30", hemi: 0.45, emissive: 0.03,
      head: { color: 0x05060c, rough: 0.04, metal: 0.55, clear: 1, clearRough: 0.01 },
      visor: null, visorRim: 0, gloss: 0, noBead: true, noFloor: true, ink: null, blush: false, glow: true, dots: false,
      colors: ["#34e0a1", "#7fb2ff", "#ff6b81"], pods: false, rim: true, rimOp: 0.26, bloom: 1.15,
      eye: "pill", eyeHL: true, eyeW: 1.1, orbit: true, orbit2: false, fx: true,
    },
    clay: { // صلصال ناعم: راس فاتح مطفي، عيون دايرية وخدود، من غير شاشة
      bg: "radial-gradient(ellipse at 50% 60%, rgba(var(--glow), 0.2), transparent 62%), #eef1f8", border: "#d9deeb",
      hemi: 0.95, head: { color: 0xf4efe8, rough: 0.55, metal: 0, clear: 0.35, clearRough: 0.4 }, emissive: 0,
      visor: null, visorRim: 0, eye: "round", ink: "#2a3050", blush: true, glow: false, dots: false,
      colors: ["#34c38f", "#6f9cff", "#ff6f7d"], orbit: false, pods: true, rim: true,
    },
    chrome: { // كروم هولو: معدن لامع وشاشة شفافة وعيون خطوط رفيعة
      bg: "radial-gradient(ellipse at 50% 60%, rgba(var(--glow), 0.2), transparent 62%), #0c1020", border: "#232a45",
      hemi: 0.9, head: { color: 0xdfe6f5, rough: 0.2, metal: 0.75, clear: 1, clearRough: 0.03 }, emissive: 0.02,
      visor: ["rgba(6,10,22,0.62)", "rgba(14,20,44,0.72)"], visorRim: 0.6, eye: "ring", ink: null, blush: false, glow: true, dots: false,
      colors: ["#5ef2d0", "#a5b8ff", "#ff7ab8"], orbit: true, pods: false, rim: true,
    },
    led: { // LED نقطي: شاشة سودا وملامح من نقط
      bg: "radial-gradient(ellipse at 50% 60%, rgba(var(--glow), 0.14), transparent 60%), #05060a", border: "#161922",
      hemi: 0.35, head: { color: 0x15161c, rough: 0.5, metal: 0.1, clear: 0.6, clearRough: 0.3 }, emissive: 0,
      visor: ["rgba(2,2,4,0.99)", "rgba(5,6,10,0.99)"], visorRim: 0.2, eye: "pill", ink: null, blush: false, glow: true, dots: true,
      colors: ["#39ff88", "#ffb23e", "#ff4040"], orbit: false, pods: true, rim: true,
    },
  };
  const TH = THEMES[stage.dataset.style || window.FACE3D_STYLE] || THEMES.neon;
  const off = () => { stage.hidden = true; window.Face3D = { set() {}, thinking() {}, reset() {} }; };
  if (typeof THREE === "undefined" || (window.Prefs === undefined ? false : Prefs.get().face3d === false)) return off();

  let renderer;
  try { renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true }); } catch (e) { return off(); }
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  stage.appendChild(renderer.domElement);

  const bare = stage.hasAttribute("data-bare"); // من غير صندوق: الوش طايف على خلفية الصفحة
  if (!bare) { stage.style.background = TH.bg; stage.style.borderColor = TH.border; }

  const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(35, 1, 0.1, 50);
  camera.position.set(0, 0, 5.6);

  // ---------- الإضاءة ----------
  scene.add(new THREE.HemisphereLight(0xaec0ff, 0x0a0f1f, TH.hemi));
  const key = new THREE.DirectionalLight(0xffffff, 0.9);
  key.position.set(-3, 4, 3);
  scene.add(key);
  const rim = new THREE.PointLight(0xffffff, 1.6, 10); // نور حافة بلون النتيجة
  rim.position.set(2.2, 1, -2.4);
  scene.add(rim);
  const under = new THREE.PointLight(0xffffff, 0.8, 8);
  under.position.set(0, -2, 1.5);
  scene.add(under);

  // ---------- الألوان ----------
  const COLORS = {
    pos: new THREE.Color(TH.colors[0]),
    neu: new THREE.Color(TH.colors[1]),
    neg: new THREE.Color(TH.colors[2]),
  };
  const glow = new THREE.Color();

  // ---------- الراس ----------
  const root = new THREE.Group();
  scene.add(root);
  const body = new THREE.Group();
  body.scale.set(1.1, 0.95, 1);
  root.add(body);

  const headMat = new THREE.MeshPhysicalMaterial({
    color: TH.head.color, roughness: TH.head.rough, metalness: TH.head.metal, clearcoat: TH.head.clear, clearcoatRoughness: TH.head.clearRough,
    emissive: 0x000000,
  });
  const head = new THREE.Mesh(new THREE.SphereGeometry(1, 96, 96), headMat);
  body.add(head);

  // خط نور رفيع على الحافة + توهج ناعم
  const rimMat = new THREE.MeshBasicMaterial({ color: 0xffffff, side: THREE.BackSide });
  const rimMesh = new THREE.Mesh(new THREE.SphereGeometry(1, 64, 64), rimMat);
  rimMesh.scale.setScalar(1.022);
  body.add(rimMesh);
  const rimGlowMat = new THREE.MeshBasicMaterial({
    color: 0xffffff, transparent: true, opacity: TH.rimOp ?? 0.14, blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.BackSide,
  });
  const rimGlow = new THREE.Mesh(new THREE.SphereGeometry(1, 48, 48), rimGlowMat);
  rimGlow.scale.setScalar(1.1);
  body.add(rimGlow);
  rimMesh.visible = rimGlow.visible = TH.rim;

  // سماعات جنب الراس بدل الودان
  const podGeo = new THREE.SphereGeometry(1, 32, 32);
  const podRingMat = new THREE.MeshBasicMaterial({ color: 0xffffff });
  const podRingGeo = new THREE.TorusGeometry(0.2, 0.014, 12, 64);
  podRingGeo.rotateY(Math.PI / 2);
  const podGroup = new THREE.Group(); podGroup.visible = TH.pods; root.add(podGroup);
  [-1, 1].forEach((s) => {
    const pod = new THREE.Mesh(podGeo, headMat);
    pod.scale.set(0.1, 0.27, 0.27);
    pod.position.set(s * 1.13, -0.02, 0);
    podGroup.add(pod);
    const pr = new THREE.Mesh(podRingGeo, podRingMat);
    pr.position.set(s * 1.2, -0.02, 0);
    podGroup.add(pr);
  });

  // حلقة مدارية رفيعة حوالين الراس (شكل "ذكي")
  const orbitMat = new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.5, blending: THREE.AdditiveBlending, depthWrite: false });
  const makeFx = () => new THREE.ShaderMaterial({
    transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending,
    uniforms: { uColor: { value: new THREE.Color() }, uTime: { value: 0 }, uBase: { value: 0.2 }, uSweep: { value: 1 }, uGlow: { value: 1 }, uFlash: { value: 0 } },
    vertexShader: "varying vec2 vUv; varying vec3 vN; varying vec3 vV; void main(){ vUv = uv; vN = normalMatrix * normal; vec4 mv = modelViewMatrix * vec4(position, 1.0); vV = -mv.xyz; gl_Position = projectionMatrix * mv; }",
    fragmentShader: "uniform vec3 uColor; uniform float uTime, uBase, uSweep, uGlow, uFlash; varying vec2 vUv; varying vec3 vN; varying vec3 vV; void main(){ float d1 = fract(uTime * 0.15915 - vUv.x); float s1 = exp(-d1 * 4.5); float d2 = fract(vUv.x + uTime * 0.07 + 0.5); float s2 = exp(-d2 * 9.0) * 0.6; float nd = abs(dot(normalize(vN), normalize(vV))); float prof = mix(0.25, 1.0, pow(nd, 1.6)); float a = (uBase + uSweep * (s1 + s2) + uFlash * 0.5) * uGlow * prof; float h = 0.5 + 0.5 * sin(vUv.x * 12.56636 + uTime * 0.6); vec3 tint = mix(uColor, uColor.gbr * 0.6 + vec3(0.4), 0.25 * h); vec3 col = mix(tint, vec3(1.0), clamp(s1 * 0.55 + uFlash * 0.6, 0.0, 1.0)); gl_FragColor = vec4(col, clamp(a, 0.0, 1.0)); }",
  });
  const fxMat = TH.fx ? makeFx() : null, fxGlowMat = TH.fx ? makeFx() : null;
  const orbitGeo = new THREE.TorusGeometry(1.52, TH.fx ? 0.016 : 0.006, TH.fx ? 12 : 8, TH.fx ? 200 : 160);
  const orbit = new THREE.Mesh(orbitGeo, fxMat || orbitMat);
  const orbitGlowGeo = TH.fx ? new THREE.TorusGeometry(1.52, 0.07, 12, 200) : null;
  const orbitGlow = TH.fx ? new THREE.Mesh(orbitGlowGeo, fxGlowMat) : null;
  const orbitBase = Float32Array.from(orbitGeo.attributes.position.array);
  const orbitGlowBase = TH.fx ? Float32Array.from(orbitGlowGeo.attributes.position.array) : null;
  const orbitHolder = new THREE.Group();
  orbitHolder.rotation.set(1.25, 0.25, 0);
  orbitHolder.add(orbit);
  if (orbitGlow) orbitHolder.add(orbitGlow);
  const bead = new THREE.Mesh(new THREE.SphereGeometry(0.035, 16, 16), new THREE.MeshBasicMaterial({ color: 0xffffff }));
  orbitHolder.add(bead);
  bead.visible = !TH.noBead;
  root.add(orbitHolder);
  orbitHolder.visible = TH.orbit;
  let satMat = null, satRoll = null;
  if (TH.saturn) { // حلقة عريضة بخطوط زي زحل، قدّامها تحت الوش وخلفها ورا الراس
    const g = new THREE.RingGeometry(1.4, 2.0, 160, 1);
    const ps = g.attributes.position, uvs = g.attributes.uv;
    for (let i = 0; i < ps.count; i++) uvs.setXY(i, (Math.hypot(ps.getX(i), ps.getY(i)) - 1.4) / 0.6, 0.5);
    const rc = document.createElement("canvas"); rc.width = 256; rc.height = 4;
    const rx = rc.getContext("2d"), rg = rx.createLinearGradient(0, 0, 256, 0);
    [[0, 0], [0.04, 0.9], [0.14, 0.4], [0.24, 0.75], [0.4, 0.18], [0.47, 0], [0.52, 0.6], [0.64, 0.9], [0.8, 0.3], [0.93, 0.6], [1, 0]]
      .forEach(([o, a]) => rg.addColorStop(o, "rgba(255,255,255," + a + ")"));
    rx.fillStyle = rg; rx.fillRect(0, 0, 256, 4);
    satMat = new THREE.MeshBasicMaterial({ map: new THREE.CanvasTexture(rc), transparent: true, opacity: 0.6, side: THREE.DoubleSide, depthWrite: false, blending: THREE.AdditiveBlending });
    const satHolder = new THREE.Group(); satHolder.rotation.set(-1.3, 0, 0); satHolder.add(new THREE.Mesh(g, satMat));
    satRoll = new THREE.Group(); satRoll.rotation.z = 0.28; satRoll.add(satHolder); root.add(satRoll);
  }
  const orbit2 = new THREE.Mesh(new THREE.TorusGeometry(1.7, 0.004, 8, 160), orbitMat);
  const orbit2Holder = new THREE.Group();
  orbit2Holder.rotation.set(1.0, -0.55, 0); orbit2Holder.add(orbit2); orbit2Holder.visible = !!TH.orbit2;
  root.add(orbit2Holder);

  // هالة ناعمة ورا الراس
  const hc = document.createElement("canvas"); hc.width = hc.height = 256;
  const hctx = hc.getContext("2d");
  const hg = hctx.createRadialGradient(128, 128, 10, 128, 128, 128);
  hg.addColorStop(0, "rgba(255,255,255,0.8)"); hg.addColorStop(0.5, "rgba(255,255,255,0.18)"); hg.addColorStop(1, "rgba(255,255,255,0)");
  hctx.fillStyle = hg; hctx.fillRect(0, 0, 256, 256);
  const haloMat = new THREE.SpriteMaterial({
    map: new THREE.CanvasTexture(hc), transparent: true, opacity: 0.35, blending: THREE.AdditiveBlending, depthWrite: false,
  });
  const halo = new THREE.Sprite(haloMat);
  halo.scale.set(4.6, 4.6, 1);
  halo.position.z = -1.3;
  scene.add(halo);

  // ---------- الشاشة والوش المرسوم (canvas) على قطعة من الكورة ----------
  const CW = 640, CH = 480; // كل راديان = 320 بكسل
  const view = document.createElement("canvas"); view.width = CW; view.height = CH;
  const layer = document.createElement("canvas"); layer.width = CW; layer.height = CH;
  const vctx = view.getContext("2d"), c = layer.getContext("2d");
  const tex = new THREE.CanvasTexture(view);
  tex.generateMipmaps = false;
  tex.minFilter = THREE.LinearFilter;
  tex.premultiplyAlpha = true;
  tex.anisotropy = 4;
  const faceMat = new THREE.MeshBasicMaterial({
    map: tex, transparent: true, premultipliedAlpha: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2,
  });
  const patch = new THREE.Mesh(
    new THREE.SphereGeometry(1.012, 96, 64, Math.PI / 2 - 1.0, 2.0, Math.PI / 2 - 0.75, 1.5),
    faceMat
  );
  body.add(patch);

  // نور على الأرض تحت الراس
  const sc = document.createElement("canvas"); sc.width = sc.height = 128;
  const sctx = sc.getContext("2d");
  const sg = sctx.createRadialGradient(64, 64, 0, 64, 64, 64);
  sg.addColorStop(0, "rgba(255,255,255,1)"); sg.addColorStop(1, "rgba(255,255,255,0)");
  sctx.fillStyle = sg; sctx.fillRect(0, 0, 128, 128);
  const shadowMat = new THREE.MeshBasicMaterial({
    map: new THREE.CanvasTexture(sc), transparent: true, opacity: 0.25, depthWrite: false, blending: THREE.AdditiveBlending,
  });
  const shadow = new THREE.Mesh(new THREE.PlaneGeometry(2.8, 2.8), shadowMat);
  shadow.rotation.x = -Math.PI / 2;
  shadow.position.y = -1.4;
  scene.add(shadow);
  shadow.visible = !TH.noFloor;
  const mkWave = () => {
    const m = new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0, blending: THREE.AdditiveBlending, depthWrite: false });
    const w = new THREE.Mesh(new THREE.TorusGeometry(1, 0.012, 8, 128), m);
    w.visible = false; root.add(w); return [w, m];
  };
  const [wave, waveMat] = mkWave(), [wave2, wave2Mat] = mkWave();

  // ---------- الحالة ----------
  const cur = { pos: 0, neu: 1, neg: 0 };
  const tgt = { pos: 0, neu: 1, neg: 0 };
  let thk = 0, isThinking = false, bounce = 0, nextBlink = 2.5, blinkT = -1;
  let pointerX = 0, pointerY = 0, lookX = 0, lookY = 0, orbitSpeed = 0.5, orbitAngle = 0;
  const t0 = performance.now();
  let spinImp = 0, pointerSpeed = 0, energy = 0, surprise = 0, shake = 0, nod = 0, waveT = -9, sweepT = 0;

  window.addEventListener("pointermove", (ev) => {
    const nx = (ev.clientX / window.innerWidth) * 2 - 1, ny = (ev.clientY / window.innerHeight) * 2 - 1;
    pointerSpeed = Math.min(1, pointerSpeed + Math.hypot(nx - pointerX, ny - pointerY) * 3);
    pointerX = nx; pointerY = ny;
  }, { passive: true });

  window.Face3D = {
    set(scores) {
      const s = scores || {};
      const p = s.Positive || 0, n = s.Negative || 0, u = s.Neutral || 0;
      const sum = p + n + u || 1;
      tgt.pos = p / sum; tgt.neg = n / sum; tgt.neu = u / sum;
      isThinking = false; bounce = 1;
      if (TH.fx) { waveT = (performance.now() - t0) / 1000; surprise = 1; spinImp = 7; shake = n > p ? 1 : 0; nod = p >= n ? 1 : 0; }
    },
    thinking(on) { isThinking = !!on; },
    reset() { tgt.pos = 0; tgt.neg = 0; tgt.neu = 1; isThinking = false; },
  };
  if (TH.fx) stage.addEventListener("pointerdown", () => { waveT = (performance.now() - t0) / 1000; surprise = 0.8; bounce = 0.7; spinImp = 6; });

  // ---------- أدوات الرسم ----------
  const smooth = (x) => { x = Math.max(0, Math.min(1, x)); return x * x * (3 - 2 * x); };

  // الحلقة بتغيّر شكلها: موجة ناعمة للإيجابي، مسننة للسلبي، 4 فصوص سريعة وقت التفكير
  function wobble(geo, base, amp, t) {
    const a = geo.attributes.position.array, P = cur.pos, N = cur.neg, T = thk;
    for (let i = 0; i < a.length; i += 3) {
      const x = base[i], y = base[i + 1], an = Math.atan2(y, x);
      const f = 1 + amp * (0.5 * Math.sin(3 * an + t * 2.2) * (1 - N) + 0.3 * Math.sin(5 * an - t * 3.3) +
        P * 0.9 * Math.sin(2 * an + t * 3) + N * 1.2 * Math.sin(9 * an + t * 9) + T * 0.9 * Math.sin(4 * an - t * 6));
      a[i] = x * f; a[i + 1] = y * f;
    }
    geo.attributes.position.needsUpdate = true;
  }

  // تحويل الملامح لنقط (ستايل LED)
  const dg = document.createElement("canvas"); dg.width = 64; dg.height = 48;
  const dctx = dg.getContext("2d", { willReadFrequently: true });
  function toDots(col) {
    dctx.clearRect(0, 0, 64, 48); dctx.drawImage(layer, 0, 0, 64, 48);
    const d = dctx.getImageData(0, 0, 64, 48).data;
    c.clearRect(0, 0, CW, CH); c.fillStyle = col;
    for (let y = 0; y < 48; y++) for (let x = 0; x < 64; x++) {
      const a = d[(y * 64 + x) * 4 + 3] / 255;
      if (a > 0.08) { c.globalAlpha = Math.min(1, a * 1.3); c.beginPath(); c.arc(x * 10 + 5, y * 10 + 5, 3.8, 0, 7); c.fill(); }
    }
    c.globalAlpha = 1;
  }

  function capsule(x, y, w, h) { // مستطيل بحواف دايرية كاملة
    const r = Math.min(w, h) / 2;
    c.beginPath();
    c.moveTo(x - w / 2 + r, y - h / 2);
    c.lineTo(x + w / 2 - r, y - h / 2);
    c.arc(x + w / 2 - r, y - h / 2 + r, r, -Math.PI / 2, 0);
    c.lineTo(x + w / 2, y + h / 2 - r);
    c.arc(x + w / 2 - r, y + h / 2 - r, r, 0, Math.PI / 2);
    c.lineTo(x - w / 2 + r, y + h / 2);
    c.arc(x - w / 2 + r, y + h / 2 - r, r, Math.PI / 2, Math.PI);
    c.lineTo(x - w / 2, y - h / 2 + r);
    c.arc(x - w / 2 + r, y - h / 2 + r, r, Math.PI, Math.PI * 1.5);
    c.closePath();
  }

  function drawFace(t, colorCss, look, blink) {
    const P = cur.pos, N = cur.neg, T = thk;
    const e = P - N; // -1 .. 1
    c.clearRect(0, 0, CW, CH);
    const fc = TH.ink || colorCss;
    c.fillStyle = fc; c.strokeStyle = fc;
    c.lineCap = "round"; c.lineJoin = "round";

    // العيون: كبسولة ناعمة، قوس مبتسم مع الإيجابي، وميلة حزينة مع السلبي
    const q = smooth((P - 0.4) / 0.35);
    const ey = 218 + look.y;
    const scan = Math.sin(t * 3.2) * 22 * T;
    for (const s of [-1, 1]) {
      const x = CW / 2 + s * (TH.eyeGap || 106) + look.x + scan;
      const h = 94 * (TH.eyeH || 1) * blink * (1 - 0.18 * N) * (1 - 0.22 * T);
      const w = 52 * (TH.eyeW || 1);
      if (q < 1) {
        c.save();
        c.globalAlpha = 1 - q;
        if (N > 0.05) {
          const yOuter = ey - h / 2 - 6, cut = 36 * smooth(N / 0.6);
          c.beginPath();
          c.moveTo(x - s * 80, yOuter + cut);
          c.lineTo(x + s * 80, yOuter);
          c.lineTo(x + s * 80, ey + h);
          c.lineTo(x - s * 80, ey + h);
          c.closePath();
          c.clip();
        }
        capsule(x, ey, TH.eye === "round" ? 62 : w, TH.eye === "round" ? h * 0.9 : h);
        if (TH.eye === "ring") { c.lineWidth = 9; c.stroke(); } else c.fill();
        if (TH.eye === "round") { c.fillStyle = "#fff"; c.beginPath(); c.arc(x - 11, ey - h * 0.2, 9, 0, 7); c.fill(); c.fillStyle = fc; }
        if (TH.eyeHL) { // لمعة صغيرة بتدّي عمق للعين
          c.fillStyle = "#fff"; c.globalAlpha = 0.5 * (1 - q);
          capsule(x - w * 0.14 + (TH.fx ? look.x * 0.35 : 0), ey - h * 0.27 + (TH.fx ? look.y * 0.3 : 0), w * 0.32, h * 0.2); c.fill();
          c.fillStyle = fc;
        }
        c.restore();
      }
      if (q > 0) {
        c.globalAlpha = q; c.lineWidth = 16;
        c.beginPath(); c.arc(x, ey + 18, 36, Math.PI * 1.12, Math.PI * 1.88); c.stroke();
        c.globalAlpha = 1;
      }
      if (TH.brows) { // حواجب رفيعة بتعبّر عن الحالة
        const bw = 40 * (TH.eyeW || 1) + 4, by = ey - h * 0.5 - 30 - P * 10 - (s === 1 ? T * 12 : 0);
        c.globalAlpha = 0.55 + 0.35 * Math.max(N, P); c.lineWidth = 8;
        c.beginPath();
        c.moveTo(x + s * bw, by + N * 9 + P * 3);
        c.quadraticCurveTo(x, by - 6 - P * 4, x - s * bw, by - N * 14 + T * 4);
        c.stroke(); c.globalAlpha = 1;
      }
    }

    // البقّ: خط رفيع بيتحول لابتسامة أو عبسة، ونقط وقت التفكير
    const my = 334 + look.y * 0.4, mx = CW / 2 + look.x * 0.6;
    const mw = 52 + 26 * Math.abs(e) + 10 * P;
    const curve = e * 30;
    if (T < 0.99) {
      c.globalAlpha = 1 - T;
      c.lineWidth = TH.mouthW || 11;
      c.beginPath(); c.moveTo(mx - mw, my - curve * 0.5);
      c.quadraticCurveTo(mx, my - curve * 0.5 + curve * 2, mx + mw, my - curve * 0.5);
      c.stroke();
    }
    if (T > 0.01) {
      c.globalAlpha = T;
      for (let i = -1; i <= 1; i++) {
        const r = 8 + 4 * (0.5 + 0.5 * Math.sin(t * 6 - i * 1.2));
        c.beginPath(); c.arc(mx + i * 30, my, r, 0, 7); c.fill();
      }
    }
    c.globalAlpha = 1;

    // الشاشة الزجاجية الغامقة
    vctx.clearRect(0, 0, CW, CH);
    if (TH.visor) {
    vctx.save();
    const vx = CW / 2, vy = CH / 2 + 6, vw = 540, vh = 330, vr = 150;
    vctx.beginPath();
    vctx.moveTo(vx - vw / 2 + vr, vy - vh / 2);
    vctx.lineTo(vx + vw / 2 - vr, vy - vh / 2);
    vctx.arc(vx + vw / 2 - vr, vy - vh / 2 + vr, vr, -Math.PI / 2, 0);
    vctx.lineTo(vx + vw / 2, vy + vh / 2 - vr);
    vctx.arc(vx + vw / 2 - vr, vy + vh / 2 - vr, vr, 0, Math.PI / 2);
    vctx.lineTo(vx - vw / 2 + vr, vy + vh / 2);
    vctx.arc(vx - vw / 2 + vr, vy + vh / 2 - vr, vr, Math.PI / 2, Math.PI);
    vctx.lineTo(vx - vw / 2, vy - vh / 2 + vr);
    vctx.arc(vx - vw / 2 + vr, vy - vh / 2 + vr, vr, Math.PI, Math.PI * 1.5);
    vctx.closePath();
    const vg = vctx.createLinearGradient(0, vy - vh / 2, 0, vy + vh / 2);
    vg.addColorStop(0, TH.visor[0]); vg.addColorStop(1, TH.visor[1]);
    vctx.fillStyle = vg; vctx.fill();
    vctx.lineWidth = 3; vctx.strokeStyle = colorCss; vctx.globalAlpha = TH.visorRim; vctx.stroke(); vctx.globalAlpha = 1;
    vctx.clip();
    const hl = vctx.createLinearGradient(vx - vw / 2, vy - vh / 2, vx, vy);
    hl.addColorStop(0, "rgba(255,255,255," + (TH.gloss ?? 0.1) + ")"); hl.addColorStop(1, "rgba(255,255,255,0)");
    vctx.fillStyle = hl; vctx.fillRect(vx - vw / 2, vy - vh / 2, vw, vh);
    if (TH.aurora) {
      [[0.7, 0.5, 0, 0.42], [-0.5, 0.8, 2.4, 0.3]].forEach(([fx, fy, ph, al]) => {
        const ax = vx + Math.sin(t * fx + ph) * 170, ay = vy + Math.cos(t * fy + ph) * 70;
        const ag = vctx.createRadialGradient(ax, ay, 0, ax, ay, 230);
        ag.addColorStop(0, colorCss + "66"); ag.addColorStop(1, colorCss + "00");
        vctx.globalAlpha = al + 0.2; vctx.fillStyle = ag; vctx.fillRect(vx - vw / 2, vy - vh / 2, vw, vh);
      });
      vctx.globalAlpha = 1;
    }
    if (TH.grid) {
      vctx.strokeStyle = colorCss; vctx.globalAlpha = 0.08; vctx.lineWidth = 1; vctx.beginPath();
      for (let gx = vx - vw / 2; gx < vx + vw / 2; gx += 36) { vctx.moveTo(gx, vy - vh / 2); vctx.lineTo(gx, vy + vh / 2); }
      for (let gy = vy - vh / 2; gy < vy + vh / 2; gy += 36) { vctx.moveTo(vx - vw / 2, gy); vctx.lineTo(vx + vw / 2, gy); }
      vctx.stroke(); vctx.globalAlpha = 1;
    }
    if (TH.scan) {
      vctx.fillStyle = "rgba(255,255,255,0.035)";
      for (let sy = vy - vh / 2; sy < vy + vh / 2; sy += 6) vctx.fillRect(vx - vw / 2, sy, vw, 1.5);
      const by = vy - vh / 2 + ((t * 60) % (vh + 80)) - 40; // خط مسح بيعدّي ببطء
      const bg = vctx.createLinearGradient(0, by - 30, 0, by + 30);
      bg.addColorStop(0, colorCss + "00"); bg.addColorStop(0.5, colorCss + "22"); bg.addColorStop(1, colorCss + "00");
      vctx.fillStyle = bg; vctx.fillRect(vx - vw / 2, by - 30, vw, 60);
    }
    if (TH.brackets) {
      vctx.strokeStyle = colorCss; vctx.globalAlpha = 0.55; vctx.lineWidth = 4; vctx.lineCap = "round"; vctx.beginPath();
      for (const bx of [-1, 1]) for (const by2 of [-1, 1]) {
        const cx = vx + bx * 222, cy = vy + by2 * 108;
        vctx.moveTo(cx, cy - by2 * 24); vctx.lineTo(cx, cy); vctx.lineTo(cx - bx * 24, cy);
      }
      vctx.stroke(); vctx.globalAlpha = 1;
    }
    vctx.restore();
    }

    // خدود (ستايل clay)
    if (TH.blush) {
      for (const sd of [-1, 1]) {
        const bx = CW / 2 + sd * 182 + look.x * 0.5, by = 292 + look.y * 0.4;
        const g = vctx.createRadialGradient(bx, by, 0, bx, by, 46);
        g.addColorStop(0, colorCss); g.addColorStop(1, colorCss + "00");
        vctx.globalAlpha = 0.22 + 0.4 * P; vctx.fillStyle = g;
        vctx.beginPath(); vctx.arc(bx, by, 46, 0, 7); vctx.fill();
      }
      vctx.globalAlpha = 1;
    }

    // توهّج + وش حاد
    if (TH.dots) toDots(colorCss);
    if (TH.glow) {
      vctx.shadowColor = colorCss; vctx.shadowBlur = CH * 0.065 * (TH.bloom || 1) * (1 + energy * 0.35);
      vctx.drawImage(layer, 0, 0);
      vctx.shadowBlur = CH * 0.02 * (TH.bloom || 1) * (1 + energy * 0.35);
      vctx.drawImage(layer, 0, 0);
      vctx.shadowBlur = 0;
    }
    vctx.drawImage(layer, 0, 0);
    tex.needsUpdate = true;
  }

  // ---------- المقاس ----------
  function resize() {
    const w = stage.clientWidth || 300, h = stage.clientHeight || 240;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.position.z = (w / h < 1 ? 7.2 : 5.6) * (TH.camScale || 1);
    camera.updateProjectionMatrix();
  }
  new ResizeObserver(resize).observe(stage);
  resize();

  // ---------- الحركة ----------
  const lerp = (a, b, k) => a + (b - a) * k;
  let visible = true;
  new IntersectionObserver((en) => { visible = en[0].isIntersecting; }).observe(stage);

  let last = 0, lastGlow = "";
  function frame(now) {
    requestAnimationFrame(frame);
    if (!visible || document.hidden) return;
    const t = (now - t0) / 1000;
    const dt = Math.min((now - last) / 1000 || 0.016, 0.1);
    last = now;

    const ease = 1 - Math.exp(-dt * 5);
    for (const k of ["pos", "neu", "neg"]) cur[k] = lerp(cur[k], tgt[k], ease);
    thk = lerp(thk, isThinking ? 1 : 0, ease);
    pointerSpeed *= Math.exp(-dt * 3); spinImp *= Math.exp(-dt * 2.2); surprise *= Math.exp(-dt * 2.6); shake *= Math.exp(-dt * 3); nod *= Math.exp(-dt * 3);
    if (TH.fx) {
      const target = 0.15 + cur.pos * 0.35 + cur.neg * 0.3 + thk * 0.8 + pointerSpeed * 0.6 + surprise * 0.7;
      energy = lerp(energy, Math.min(1.4, target), 1 - Math.exp(-dt * 6));
    }

    glow.setRGB(
      COLORS.pos.r * cur.pos + COLORS.neu.r * cur.neu + COLORS.neg.r * cur.neg,
      COLORS.pos.g * cur.pos + COLORS.neu.g * cur.neu + COLORS.neg.g * cur.neg,
      COLORS.pos.b * cur.pos + COLORS.neu.b * cur.neu + COLORS.neg.b * cur.neg
    );
    const css = "#" + glow.getHexString();
    rimMat.color.copy(glow); rimGlowMat.color.copy(glow); podRingMat.color.copy(glow);
    orbitMat.color.copy(glow); bead.material.color.copy(glow);
    if (satMat) { satMat.color.copy(glow); satRoll.rotation.z = 0.28 + Math.sin(t * 0.5) * 0.02; }
    haloMat.color.copy(glow); shadowMat.color.copy(glow);
    rim.color.copy(glow); under.color.copy(glow);
    headMat.emissive.copy(glow).multiplyScalar(TH.emissive * (1 + energy * 2.5));
    const glowStr = Math.round(glow.r * 255) + "," + Math.round(glow.g * 255) + "," + Math.round(glow.b * 255);
    if (glowStr !== lastGlow) { // الصفحة كلها بتاخد لون الحالة
      lastGlow = glowStr;
      stage.style.setProperty("--glow", glowStr);
      if (bare) document.documentElement.style.setProperty("--glow", glowStr);
    }

    // رمشة ناعمة كل كام ثانية
    let blink = 1;
    if (!reduced) {
      if (blinkT >= 0) {
        const k = (t - blinkT) / 0.18;
        blink = k >= 1 ? 1 : Math.max(0.06, Math.abs(1 - 2 * k));
        if (k >= 1) blinkT = -1;
      } else if (t > nextBlink) { blinkT = t; nextBlink = t + 2.8 + Math.random() * 3.2; }
    }

    // العين بتتبع الماوس بنعومة
    const lk = 1 - Math.exp(-dt * 6);
    lookX = lerp(lookX, reduced ? 0 : pointerX * 18, lk);
    lookY = lerp(lookY, reduced ? 0 : pointerY * 12, lk);
    drawFace(t, css, { x: lookX, y: lookY }, blink * (1 + (TH.fx ? surprise * 0.22 + Math.max(0, 1 - Math.hypot(pointerX, pointerY) * 1.6) * 0.1 : 0)));

    bounce *= Math.exp(-dt * 4.5);
    let lift = 0;
    if (!reduced) {
      lift = Math.sin(t * 1.4) * 0.045 + Math.sin(bounce * 10) * bounce * 0.12;
      const rk = 1 - Math.exp(-dt * 5);
      root.rotation.y = lerp(root.rotation.y, pointerX * 0.32 + thk * Math.sin(t * 2) * 0.12 + Math.sin(t * 38) * shake * 0.09, rk);
      root.rotation.x = lerp(root.rotation.x, pointerY * 0.16 + Math.sin(t * 9) * nod * 0.1, rk);
      root.rotation.z = lerp(root.rotation.z, thk * 0.06 - cur.neg * 0.04, rk);
      halo.material.opacity = 0.33 + Math.sin(t * 2) * 0.04 + thk * 0.08 + energy * 0.12;
    }

    // الحلقة المدارية بتسرّع وقت التفكير
    orbitSpeed = lerp(orbitSpeed, TH.fx ? 0.45 + cur.pos * 0.9 + thk * 2.6 + pointerSpeed * 2.2 - cur.neg * 0.25 : 0.45 + thk * 2.4, ease);
    orbitAngle += dt * (orbitSpeed + spinImp);
    orbit.rotation.z = orbitAngle * 0.2;
    orbit2.rotation.z = -orbitAngle * 0.15;
    bead.position.set(Math.cos(orbitAngle) * 1.52, Math.sin(orbitAngle) * 1.52, 0);
    orbitMat.opacity = 0.3 + thk * 0.3;
    if (TH.fx) {
      sweepT += dt * (1.3 + energy * 3.6 + spinImp * 0.9);
      const flick = 1 - cur.neg * 0.35 * (Math.random() < 0.08 ? 1 : 0);
      const flash = Math.min(1, surprise * 0.8 + cur.pos * 0.1 * (0.5 + 0.5 * Math.sin(t * 5)) + cur.neg * (Math.random() < 0.05 ? 0.7 : 0));
      const base = (0.16 + energy * 0.2) * (0.8 + 0.2 * blink) * flick, sweep = 1.0 + energy * 1.1;
      for (const [m, bs, sw, gl] of [[fxMat, 1, 1, 1], [fxGlowMat, 0.16, 0.5, 0.55]]) {
        const u = m.uniforms; u.uTime.value = sweepT; u.uColor.value.copy(glow);
        u.uFlash.value = flash; u.uBase.value = base * bs; u.uSweep.value = sweep * sw; u.uGlow.value = gl;
      }
      const amp = 0.012 + energy * 0.05 + surprise * 0.05;
      wobble(orbitGeo, orbitBase, amp, t); wobble(orbitGlowGeo, orbitGlowBase, amp, t);
      orbit.rotation.z = orbitAngle * 0.5; orbitGlow.rotation.z = orbit.rotation.z;
      orbitHolder.scale.setScalar(1 + bounce * 0.1 + cur.pos * 0.04 - cur.neg * 0.06 + thk * Math.sin(t * 6) * 0.02 + surprise * 0.1);
      orbitHolder.rotation.x = 1.25 + pointerY * 0.35 - cur.neg * 0.25 + Math.sin(t * 0.8) * 0.04 + Math.sin(t * 14) * surprise * 0.14;
      orbitHolder.rotation.y = 0.25 + pointerX * 0.4;
      orbitHolder.rotation.z = thk * Math.sin(t * 3) * 0.08 + (Math.random() - 0.5) * cur.neg * 0.04;
      rimGlowMat.opacity = 0.26 + energy * 0.14;
      for (const [w, mt, dl] of [[wave, waveMat, 0]]) { // موجة بتطلع من الوش مع كل نتيجة أو ضغطة
        const k = (t - waveT - dl) / 1.2;
        if (k > 0 && k < 1) { w.visible = true; w.scale.setScalar(1.25 + (1 - Math.pow(1 - k, 3)) * 1.5); mt.opacity = Math.pow(1 - k, 2) * 0.9; mt.color.copy(glow); } else w.visible = false;
      }
    }

    root.position.y = lift;
    root.scale.setScalar(1 + bounce * 0.04);
    const s = 1 - lift * 0.5;
    shadow.scale.set(s, s, s);
    shadowMat.opacity = 0.25 - lift * 0.4;

    renderer.render(scene, camera);
  }
  requestAnimationFrame(frame);
})();
