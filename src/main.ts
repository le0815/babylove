import './style.css';

// 3D entry point (three.js) is added in T3.0 — see docs/TECH_3D.md.
const stage = document.getElementById('stage');
if (!stage) throw new Error('#stage missing');
