// Работает в MAIN-мире страницы: подменяет микрофон в navigator.mediaDevices.
(() => {
  'use strict';

  const DEVICE_ID = 'fake-mic-capital';
  const GROUP_ID = 'fake-mic-group';
  const LABEL = 'Фейковый микрофон (Капитал, гл. 1)';
  const ACTIVATION_EVENTS = ['pointerdown', 'pointerup', 'keydown', 'touchend', 'click'];

  const mediaDevices = navigator.mediaDevices;
  const originalGetUserMedia = mediaDevices.getUserMedia.bind(mediaDevices);
  const originalEnumerateDevices = mediaDevices.enumerateDevices.bind(mediaDevices);
  const originalQuery = Permissions.prototype.query;

  let audio = null; // Promise<{ ctx: AudioContext, buffer: AudioBuffer }>

  function loadAudio() {
    if (!audio) {
      audio = (async () => {
        const url = document.getElementById('fake-mic-audio')?.textContent;
        if (!url) throw new Error('bridge.js не передал адрес аудио');
        const ctx = new AudioContext();
        const data = await (await fetch(url)).arrayBuffer();
        return { ctx, buffer: await ctx.decodeAudioData(data) };
      })();
      // Следующий запрос сможет попробовать ещё раз.
      audio.catch(() => {
        audio = null;
      });
    }
    return audio;
  }

  // Без жеста пользователя страница может держать контекст в suspended — тогда трек молчит.
  function resume(ctx) {
    if (ctx.state === 'running') return;
    const tryResume = () => ctx.resume().catch(() => {});
    tryResume();
    const release = () => ACTIVATION_EVENTS.forEach((type) => window.removeEventListener(type, tryResume, true));
    ACTIVATION_EVENTS.forEach((type) => window.addEventListener(type, tryResume, true));
    ctx.addEventListener('statechange', () => ctx.state === 'running' && release());
  }

  async function createTrack() {
    let ctx;
    let buffer = null;
    try {
      ({ ctx, buffer } = await loadAudio());
    } catch (error) {
      console.warn('[fake-mic] не удалось загрузить аудио, микрофон будет молчать', error);
      ctx = new AudioContext();
    }
    resume(ctx);

    const destination = ctx.createMediaStreamDestination();
    if (buffer) {
      const source = ctx.createBufferSource();
      source.buffer = buffer;
      source.loop = true;
      source.connect(destination);
      source.start();
    }

    const [track] = destination.stream.getAudioTracks();
    track.getSettings = () => ({
      deviceId: DEVICE_ID,
      groupId: GROUP_ID,
      sampleRate: buffer?.sampleRate ?? ctx.sampleRate,
      channelCount: buffer?.numberOfChannels ?? 1,
      echoCancellation: false,
      noiseSuppression: false,
      autoGainControl: false,
    });
    return track;
  }

  mediaDevices.getUserMedia = async function (constraints = {}) {
    if (!constraints.audio) return originalGetUserMedia(constraints);

    const track = await createTrack();
    if (!constraints.video) return new MediaStream([track]);

    try {
      const stream = await originalGetUserMedia({ ...constraints, audio: false });
      stream.addTrack(track);
      return stream;
    } catch (error) {
      track.stop();
      throw error;
    }
  };

  mediaDevices.enumerateDevices = async function () {
    const devices = await originalEnumerateDevices();
    if (devices.some((device) => device.kind === 'audioinput')) return devices;
    const fake = {
      deviceId: DEVICE_ID,
      groupId: GROUP_ID,
      kind: 'audioinput',
      label: LABEL,
      toJSON: () => ({ deviceId: DEVICE_ID, groupId: GROUP_ID, kind: 'audioinput', label: LABEL }),
    };
    return [...devices, fake];
  };

  Permissions.prototype.query = function (description) {
    if (description && description.name === 'microphone') {
      const status = new EventTarget();
      Object.assign(status, { name: 'microphone', state: 'granted', onchange: null });
      return Promise.resolve(status);
    }
    return originalQuery.call(this, description);
  };
})();
