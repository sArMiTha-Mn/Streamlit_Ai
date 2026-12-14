// Browser side of voice: record from the microphone, and play spoken answers.
// Speech-to-text and text-to-speech both happen on the backend (see backend/app/voice).
export class Recorder {
  async start() {
    if (!navigator.mediaDevices?.getUserMedia) throw new Error("This browser cannot record audio.");
    this.stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    this.chunks = [];
    this.rec = new MediaRecorder(this.stream);
    this.rec.ondataavailable = (e) => e.data.size && this.chunks.push(e.data);
    this.rec.start();
  }
  stop() {
    return new Promise((resolve) => {
      this.rec.onstop = () => {
        this.stream.getTracks().forEach((t) => t.stop());
        resolve(new Blob(this.chunks, { type: this.rec.mimeType || "audio/webm" }));
      };
      this.rec.stop();
    });
  }
  cancel() {
    try { this.rec?.stop(); } catch { /* already stopped */ }
    this.stream?.getTracks().forEach((t) => t.stop());
  }
}

let audio = null;
let onEnd = null;
export function stopSpeaking() {
  if (audio) { audio.pause(); audio = null; }
  if (onEnd) { onEnd(); onEnd = null; }
}
export async function playBlob(blob, ended) {
  stopSpeaking();
  const url = URL.createObjectURL(blob);
  audio = new Audio(url);
  onEnd = ended;
  audio.onended = () => { URL.revokeObjectURL(url); stopSpeaking(); };
  await audio.play();
}
