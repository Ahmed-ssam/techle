// The speech bubble of the robot. A press plays "krr krr krr" and makes the robot giggle.
// The sound is made here, note by note, so there is no recording to download.

const GAP = 0.27; // seconds from one "krr" to the next
const PITCH = [345, 400, 365]; // how high each "krr" starts, in hertz
let speaker;

function noise(ctx) {
  const buffer = ctx.createBuffer(1, ctx.sampleRate * 0.3, ctx.sampleRate);
  const samples = buffer.getChannelData(0);
  for (let i = 0; i < samples.length; i += 1) samples[i] = Math.random() * 2 - 1;
  return buffer;
}

function filtered(ctx, source, to, bands) {
  for (const [frequency, q, loudness] of bands) {
    const band = ctx.createBiquadFilter();
    band.type = "bandpass";
    band.frequency.value = frequency;
    band.Q.value = q;
    const level = ctx.createGain();
    level.gain.value = loudness;
    source.connect(band).connect(level).connect(to);
  }
}

function krr(ctx, out, hiss, at, pitch) {
  // "k": a short click of noise.
  const click = ctx.createBufferSource();
  click.buffer = hiss;
  const tap = ctx.createGain();
  tap.gain.setValueAtTime(0.0001, at);
  tap.gain.exponentialRampToValueAtTime(1.6, at + 0.004);
  tap.gain.exponentialRampToValueAtTime(0.0001, at + 0.04);
  filtered(ctx, click, tap, [[1700, 1.4, 1], [3200, 2, 0.6]]);
  tap.connect(out);
  click.start(at);
  click.stop(at + 0.05);

  // "rr": a voice that the tip of the tongue opens and closes 27 times a second.
  const from = at + 0.03;
  const to = at + 0.22;
  const voice = ctx.createOscillator();
  voice.type = "sawtooth";
  voice.frequency.setValueAtTime(pitch, from);
  voice.frequency.linearRampToValueAtTime(pitch * 1.12, from + 0.05);
  voice.frequency.exponentialRampToValueAtTime(pitch * 0.82, to);
  const breath = ctx.createBufferSource();
  breath.buffer = hiss;
  const airy = ctx.createGain();
  airy.gain.value = 0.12;
  const tongue = ctx.createGain();
  tongue.gain.value = 0.55;
  const flutter = ctx.createOscillator();
  flutter.frequency.value = 27;
  const depth = ctx.createGain();
  depth.gain.value = 0.45;
  flutter.connect(depth).connect(tongue.gain);
  const shape = ctx.createGain();
  shape.gain.setValueAtTime(0.0001, from);
  shape.gain.exponentialRampToValueAtTime(1, from + 0.025);
  shape.gain.setValueAtTime(1, to - 0.07);
  shape.gain.exponentialRampToValueAtTime(0.0001, to);
  filtered(ctx, voice, tongue, [[520, 3, 1], [1500, 6, 0.8], [2300, 7, 0.45]]);
  filtered(ctx, breath, airy, [[1800, 1, 1]]);
  airy.connect(tongue);
  tongue.connect(shape).connect(out);
  for (const part of [voice, breath, flutter]) {
    part.start(from);
    part.stop(to + 0.01);
  }
}

export function giggle(ctx, start) {
  const out = ctx.createGain();
  out.gain.value = 1.2;
  out.connect(ctx.destination);
  const hiss = noise(ctx);
  PITCH.forEach((pitch, i) => krr(ctx, out, hiss, start + i * GAP, pitch * (0.96 + Math.random() * 0.08)));
}

export default function ({ parentElement }) {
  const bubble = parentElement.querySelector("button");
  let over;
  bubble.onclick = async () => {
    // The words and the robot move first: they work even where the browser has no sound.
    const hero = document.querySelector(".st-key-hero");
    for (const element of [bubble, hero]) element?.removeAttribute("data-giggle");
    void bubble.offsetWidth; // starts the movement again when it is pressed twice
    for (const element of [bubble, hero]) element?.setAttribute("data-giggle", "");
    clearTimeout(over);
    over = setTimeout(() => [bubble, hero].forEach((element) => element?.removeAttribute("data-giggle")), 1100);
    try {
      speaker ??= new AudioContext();
      await speaker.resume();
      giggle(speaker, speaker.currentTime + 0.03);
    } catch {
      // No sound here. The giggle can still be seen.
    }
  };
}
