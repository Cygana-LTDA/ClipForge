import React, { useEffect, useLayoutEffect, useRef, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { assets, clock, durations, proxyTime, sceneAt, sequence, visibleItems } from './sequence.mjs';
import './style.css';

const fixtureRoute = new URL(location.href);
const requestedDuration = Number(fixtureRoute.searchParams.get('minutes'));
const minutes = durations.includes(requestedDuration) ? requestedDuration : 5;
const fixture = sequence(minutes);
const requestedScene = Number(fixtureRoute.searchParams.get('scene'));
const initialScene = fixture.scenes[requestedScene - 1] ?? fixture.scenes[0];
const rowHeight = 62;

function view() {
  return location.hash === '#timeline' ? 'timeline' : 'story';
}

function writeRoute(sceneId, pane) {
  const url = new URL(location.href);
  url.searchParams.set('minutes', minutes);
  url.searchParams.set('scene', sceneId);
  url.hash = pane;
  history.replaceState(null, '', url);
}

function useViewport(element) {
  const [box, setBox] = useState({ left: 0, top: 0, width: 0, height: 0 });
  const read = () => {
    const node = element.current;
    if (node) {
      setBox({ left: node.scrollLeft, top: node.scrollTop, width: node.clientWidth, height: node.clientHeight });
    }
  };
  useLayoutEffect(() => {
    const observer = new ResizeObserver(read);
    observer.observe(element.current);
    read();
    return () => observer.disconnect();
  }, []);
  return [box, read];
}

function Story({ current, choose, changes }) {
  const scroll = useRef(null);
  const focusRequested = useRef(false);
  const [{ top, height }, onScroll] = useViewport(scroll);
  const start = Math.max(0, Math.floor(top / rowHeight) - 2);
  const end = Math.ceil((top + height) / rowHeight) + 2;
  useLayoutEffect(() => {
    const node = scroll.current;
    const startOfScene = (current.id - 1) * rowHeight;
    if (startOfScene < node.scrollTop || startOfScene + rowHeight > node.scrollTop + node.clientHeight) {
      node.scrollTop = startOfScene;
    }
  }, [current.id]);
  useLayoutEffect(() => {
    if (focusRequested.current) {
      const button = scroll.current.querySelector('[aria-current]');
      if (button) {
        button.focus({ preventScroll: true });
        focusRequested.current = false;
      }
    }
  }, [current.id, start, end]);

  function browse(event) {
    const offsets = { ArrowUp: -1, ArrowDown: 1 };
    if (!(event.key in offsets)) return;
    event.preventDefault();
    const next = fixture.scenes[current.id - 1 + offsets[event.key]];
    if (next) {
      focusRequested.current = true;
      choose(next.start);
    }
  }

  return <div ref={scroll} className="story viewport" onScroll={onScroll}>
    <ol aria-label="Cenas do roteiro" onKeyDown={browse} style={{ height: fixture.scenes.length * rowHeight }}>
      {fixture.scenes.slice(start, end).map(scene => {
        const asset = assetFor(scene, changes);
        return <li key={scene.id} aria-posinset={scene.id} aria-setsize={fixture.scenes.length}
          style={{ top: (scene.id - 1) * rowHeight }}>
          <button type="button" onClick={() => choose(scene.start)} tabIndex={scene.id === current.id ? 0 : -1}
            aria-current={scene.id === current.id ? 'true' : undefined}>
            <span className="time">{clock(scene.start)}</span>
            <span>Cena {scene.id} · {scene.label}<small>Capítulo {scene.chapter} · {asset.label}</small></span>
          </button>
        </li>;
      })}
    </ol>
  </div>;
}

function Timeline({ time, navigation, choose, changes }) {
  const scroll = useRef(null);
  const [zoom, setZoom] = useState(32);
  const [{ left, width }, onScroll] = useViewport(scroll);
  const start = Math.max(0, (left - 80) / zoom);
  const end = Math.min(fixture.duration, (left + width + 80) / zoom);

  // Explicit navigation follows the cursor. Scrolling freely leaves it where it is.
  useLayoutEffect(() => {
    const node = scroll.current;
    node.scrollLeft = Math.max(0, time * zoom - node.clientWidth / 3);
  }, [navigation, zoom]);

  function handleKeys(event) {
    if (event.currentTarget !== event.target) return;
    const times = { ArrowLeft: time - 1, ArrowRight: time + 1, Home: 0, End: fixture.duration };
    if (!(event.key in times)) return;
    event.preventDefault();
    choose(times[event.key]);
  }

  const ruler = visibleItems({ step: 5, length: 0.01 }, start, end, fixture.duration);
  return <>
    <div className="toolbar">
      <label>Zoom <select value={zoom} onChange={event => setZoom(Number(event.target.value))}>
        <option value={16}>16 px/s</option><option value={32}>32 px/s</option><option value={64}>64 px/s</option>
      </select></label>
      <span id="timeline-keys">Use ← → para mover o cursor e Home ou End para ir aos extremos.</span>
    </div>
    <div className="timeline" aria-label="Faixas da sequência">
      <div className="track-labels" aria-hidden="true"><span>Tempo</span>{fixture.tracks.map(track => <span key={track.id}>{track.label}</span>)}</div>
      <div className="timeline-scroll viewport" role="region" aria-label="Janela da linha do tempo" aria-describedby="timeline-keys"
        ref={scroll} tabIndex={0} onKeyDown={handleKeys} onScroll={onScroll}>
        <div className="tracks" style={{ width: fixture.duration * zoom }}>
          <div className="ruler" aria-hidden="true">
            {ruler.map(mark => <span key={mark.index} style={{ left: mark.start * zoom }}>{clock(mark.start)}</span>)}
          </div>
          {fixture.tracks.map(track => <div className={`track ${track.id}`} role="group" aria-label={track.label} key={track.id}>
            {visibleItems(track, start, end, fixture.duration).map(clip => {
              const scene = sceneAt(fixture, clip.start);
              const asset = track.id === 'video' ? assetFor(scene, changes) : null;
              const label = asset ? `Cena ${scene.id} · ${asset.label}` : `${track.label} · trecho ${clip.index + 1}`;
              return <button key={clip.index} type="button" tabIndex={-1} aria-label={label} title={label} data-timeline-item=""
                aria-current={clip.start <= time && time < clip.end ? 'true' : undefined}
                style={{ left: clip.start * zoom, width: (clip.end - clip.start) * zoom - 1, '--clip-color': asset?.color }}
                onClick={() => choose(clip.start, false)}>{track.id === 'captions' ? '' : label}</button>;
            })}
          </div>)}
          <div className="playhead" style={{ left: time * zoom }} aria-hidden="true" />
        </div>
      </div>
    </div>
  </>;
}

function assetFor(scene, changes) {
  return assets.find(asset => asset.id === (changes.get(scene.id) ?? scene.assetId));
}

function Preview({ scene, asset, time }) {
  const video = useRef(null);
  const [mediaStatus, setMediaStatus] = useState('Carregando proxy…');
  const [seek, setSeek] = useState(null);
  const [waveform, setWaveform] = useState(null);
  const [waveformError, setWaveformError] = useState(false);
  const sourceTime = proxyTime(scene, asset, time);

  useEffect(() => {
    const node = video.current;
    let callback;
    let started;
    const handleFrame = (_now, metadata) => {
      // Measure a presented frame after seek, not just the update of currentTime.
      if (Math.abs(metadata.mediaTime - sourceTime) <= 1 / 24 + 1e-5) {
        setSeek({ sourceTime, mediaTime: metadata.mediaTime, duration: performance.now() - started });
      } else {
        callback = node.requestVideoFrameCallback(handleFrame);
      }
    };
    const seekTo = () => {
      started = performance.now();
      callback = node.requestVideoFrameCallback(handleFrame);
      node.currentTime = sourceTime;
    };
    if (node.readyState >= HTMLMediaElement.HAVE_METADATA) seekTo();
    else node.addEventListener('loadedmetadata', seekTo, { once: true });
    return () => {
      node.removeEventListener('loadedmetadata', seekTo);
      if (callback !== undefined) node.cancelVideoFrameCallback(callback);
    };
  }, [sourceTime]);

  useEffect(() => {
    const controller = new AbortController();
    fetch('/media/waveform.json', { signal: controller.signal })
      .then(response => {
        if (!response.ok) throw new Error('Missing proxy waveform');
        return response.json();
      })
      .then(data => {
        if (data.bucketMs !== 125 || !Array.isArray(data.peaks) || data.peaks.length !== 120
          || data.peaks.some(peak => !Number.isFinite(peak) || peak < 0 || peak > 1)) {
          throw new Error('Invalid proxy waveform');
        }
        setWaveform(data);
      })
      .catch(() => {
        if (!controller.signal.aborted) setWaveformError(true);
      });
    return () => controller.abort();
  }, []);

  const peaks = waveform?.peaks?.slice(asset.proxyStart * 8, (asset.proxyStart + 5) * 8);
  return <section className="panel preview" aria-labelledby="preview-title">
    <div className="panel-title"><h2 id="preview-title">Prévia no cursor</h2><span className="time">{clock(time)}</span></div>
    <video ref={video} src="/media/proxy.mp4" preload="auto" muted playsInline aria-label="Prévia do proxy"
      onLoadedMetadata={() => setMediaStatus('Proxy local · 640 × 360')}
      onError={() => setMediaStatus('Proxy indisponível. Gere a mídia de teste.')} />
    <p className="preview-info" aria-live="polite">{mediaStatus} <span>Origem {sourceTime.toFixed(3)} s</span></p>
    {waveformError && <p role="status">Picos de áudio indisponíveis.</p>}
    {peaks && <div className="waveform" aria-label="Picos de áudio do proxy" role="img">{peaks.map((peak, index) => <i key={index} style={{ height: `${8 + 92 * peak}%` }} />)}</div>}
    {/* The metric is exposed in the rendered surface for browser-based verification. */}
    <output aria-label="Tempo de seek" data-media-time={seek?.mediaTime} data-source-time={seek?.sourceTime} data-seek-ms={seek?.duration} hidden />
  </section>;
}

function Inspector({ scene, asset, changes, apply, undo }) {
  const [selection, setSelection] = useState(asset.id);
  useEffect(() => setSelection(asset.id), [scene.id, asset.id]);
  return <aside className="panel inspector" aria-labelledby="inspector-title">
    <h2 id="inspector-title">Inspetor</h2>
    <p className="current-scene">Cena {scene.id} · {scene.label}</p>
    <dl><div><dt>Capítulo</dt><dd>{scene.chapter}</dd></div>
      <div><dt>Intervalo</dt><dd>{clock(scene.start)}–{clock(scene.end)}</dd></div>
      <div><dt>Asset na cena</dt><dd>{asset.label}</dd></div></dl>
    <form onSubmit={event => { event.preventDefault(); apply(selection); }}>
      <label htmlFor="asset">Asset da biblioteca</label>
      <select id="asset" value={selection} onChange={event => setSelection(event.target.value)}>
        {assets.map(option => <option key={option.id} value={option.id}>{option.label}</option>)}
      </select>
      <button type="submit" className="primary" disabled={selection === asset.id}>Aplicar asset à cena</button>
      <button type="button" disabled={!changes.has(scene.id)} onClick={undo}>Restaurar asset original</button>
    </form>
  </aside>;
}

function Library() {
  const [search, setSearch] = useState('');
  const filtered = assets.filter(asset => asset.label.toLocaleLowerCase('pt-BR').includes(search.trim().toLocaleLowerCase('pt-BR')));
  return <section className="panel library" aria-labelledby="library-title">
    <div className="panel-title"><h2 id="library-title">Biblioteca</h2><label>Filtrar assets <input type="search" value={search} onChange={event => setSearch(event.target.value)} /></label></div>
    <ul>{filtered.map(asset => <li key={asset.id}>
      <img src={`/media/${asset.id}.jpg`} alt="" loading="lazy" /><strong>{asset.label}</strong><small>Sintético · 5 s · Local</small>
    </li>)}</ul>
    {filtered.length === 0 && <p role="status">Nenhum asset encontrado.</p>}
  </section>;
}

function App() {
  const [pane, setPane] = useState(view);
  const [time, setTime] = useState(initialScene.start);
  const [navigation, setNavigation] = useState(0);
  const [jump, setJump] = useState(String(initialScene.id));
  const [changes, setChanges] = useState(() => new Map());
  const active = sceneAt(fixture, time);
  const asset = assetFor(active, changes);

  useEffect(() => {
    const changePane = () => setPane(view());
    window.addEventListener('hashchange', changePane);
    return () => window.removeEventListener('hashchange', changePane);
  }, []);

  function choose(target, follow = true) {
    const bounded = Math.max(0, Math.min(target, fixture.duration));
    const next = sceneAt(fixture, bounded).id;
    setTime(bounded);
    setJump(String(next));
    if (follow) setNavigation(value => value + 1);
    writeRoute(next, pane);
  }

  function changeAsset(id) {
    setChanges(previous => {
      const updated = new Map(previous);
      if (id === active.assetId) updated.delete(active.id);
      else updated.set(active.id, id);
      return updated;
    });
  }

  return <>
    <header className="app-header"><div><p>ClipForge</p><h1>Protótipo long-form</h1></div>
      <nav aria-label="Projetos de teste">{durations.map(length => <a key={length} href={`/?minutes=${length}#${pane}`} aria-current={length === minutes ? 'page' : undefined}>{length} min</a>)}</nav>
    </header>
    <main>
      <div className="workspace">
        <Preview scene={active} asset={asset} time={time} />
        <Inspector scene={active} asset={asset} changes={changes} apply={changeAsset} undo={() => changeAsset(active.assetId)} />
        <section className="panel edit" aria-labelledby="edit-title">
          <div className="panel-title"><h2 id="edit-title">Sequência</h2><span>{fixture.scenes.length} cenas · {fixture.duration * 2} cues</span></div>
          <nav aria-label="Visualizações da sequência" className="pane-nav">
            <a href="#story" aria-current={pane === 'story' ? 'page' : undefined}>Story view</a>
            <a href="#timeline" aria-current={pane === 'timeline' ? 'page' : undefined}>Timeline view</a>
          </nav>
          <form className="toolbar" onSubmit={event => { event.preventDefault(); choose(fixture.scenes[Number(jump) - 1].start); }}>
            <button type="button" disabled={active.id === 1} onClick={() => choose(active.start - 5)}>Cena anterior</button>
            <label>Ir à cena <input aria-label="Número da cena" type="number" min="1" max={fixture.scenes.length} value={jump} required onChange={event => setJump(event.target.value)} /></label>
            <button type="submit">Ir</button>
            <button type="button" disabled={active.id === fixture.scenes.length} onClick={() => choose(active.end)}>Próxima cena</button>
          </form>
          {pane === 'story' ? <Story current={active} choose={choose} changes={changes} />
            : <Timeline time={time} navigation={navigation} choose={choose} changes={changes} />}
          <p className="selection" role="status">Cena {active.id} · {clock(time)} · {asset.label}</p>
        </section>
        <Library />
      </div>
    </main>
  </>;
}

createRoot(document.getElementById('root')).render(<App />);
