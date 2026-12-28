/**
 * Validator of `clipforge.animation-document` v2, and v1 for read compatibility
 * (docs/index.html#animacao-documento and #animacao-validacao). The C# validator in ClipForge.Core implements the
 * same rules; both must produce the same (severity, code, path) set and the
 * same resolved composition for every fixture in animation/fixtures/.
 *
 * Principles that must stay true:
 * - nothing is repaired: invalid input is an error, defaults only appear in the
 *   resolved composition, the stored document keeps its bytes;
 * - all independent errors are collected, dependent ones are suppressed (the
 *   suppression rules are listed in the spec and commented where applied);
 * - all timing math is integer (microseconds, then frames), identical in C#.
 */

import { retiredEntry } from '../catalog/retired.ts';
import type { AnimationManifest, CatalogEntry, DurationRule } from '../manifest/types.ts';
import { entryForFormat } from '../manifest/entry-formats.ts';
import { entryKey } from '../manifest/types.ts';
import {
  DESTINATIONS,
  DOCUMENT_CONTRACT,
  DOCUMENT_FPS,
  DOCUMENT_VERSION,
  DOCUMENT_VERSIONS,
  DIRECTED_TRANSITIONS,
  MAX_SCENES,
  MUSIC_DEFAULTS,
  MUSIC_MAX_START_SECONDS,
  MUSIC_TRACK_ID_MAX_LENGTH,
  SONIFY_DEFAULTS,
  SONIFY_HZ_RANGE,
  SONIFY_MODES,
  SONIFY_SCALES,
  SONIFY_SCENES_MAX,
  SONIFY_WAVEFORMS,
  SOURCE_ORIGINS,
  TRANSITION_CURVES,
  TRANSITION_DEFAULTS,
  TRANSITION_DIRECTIONS,
  TRANSITION_FRAMES,
  TRANSITION_KINDS,
  documentFormats,
  microsecondsToFrameCeil,
  microsecondsToFrameFloor,
  secondsToMicroseconds,
  wordFrames,
  type Destination,
  type DocumentVersion,
  type EntryRef,
  type NarrationRef,
  type ResolvedComposition,
  type ResolvedMusic,
  type ResolvedSonify,
  type SonifySound,
  type ResolvedDataSeries,
  type ResolvedLayer,
  type ResolvedScene,
  type ResolvedWord,
  type SceneTiming,
  type Transition,
} from '../composition/types.ts';
import { frameFormat, type FrameFormat } from '../frame-formats.ts';
import { sameWobbles, trackWarnings, wordFrameFrom, type PlacedWobble, type Track } from '../time/track.ts';
import { decodeUtf8, isWellFormedUtf16, parseJson, toPlain, type JsonNode, type JsonObjectNode } from './json.ts';
import {
  ENTRY_ID_PATTERN,
  HTTP_URL_PATTERN,
  IssueList,
  SHA256_PATTERN,
  SLUG_PATTERN,
  isCalendarDate,
  isUuid,
  sameUuid,
  type ValidationIssue,
} from './issues.ts';
import { checkTrack, countNewWords, propOf, resolveProps, validateProps, visibleTexts, type PropContext, type TrackUse } from './props.ts';
import { wrongLinks } from './links.ts';
import { hostedGrounds, hostingCycles, wrongMembers, wrongPatterns, wrongSquashes, type HostingLayer, type LayerRefUse } from './layer-hosting.ts';
import { INT32_MAX, Reader } from './reader.ts';
import { sha256Hex } from './sha256.ts';
import { checkCaptionFixRange, readCaptionFixes } from './caption-fixes.ts';
import { FRAME_BEYOND_SCENE, framesBeyondScene } from './scene-frames.ts';
import { invalidTex, TEX_INVALID } from './tex.ts';
import { checkRoute } from './route.ts';
import { checkShots } from './shots.ts';
import { isSonifiedTemplate, SONIFIED_TEMPLATES } from '../audio/sonify-templates.ts';

/** Maximum document size in UTF-8 bytes. */
export const MAX_DOCUMENT_BYTES = 2 * 1024 * 1024;
export const REELS_WARNING_FRAMES = 2700; // 90 s, Facebook Reels limit; Reels is vertical
export const MAX_LAYERS = 32;
export const MAX_SERIES = 32;
export const MIN_POINTS = 2;
/** Of a source with `origin`: the result of a calculation, or a fact of a document, is one number. */
export const MIN_POINTS_WITH_ORIGIN = 1;
const MAX_SOURCE_NOTE = 500;
export const MAX_POINTS = 2000;
export const MAX_WORDS_PER_SECOND = 10;
/**
 * "Narração não cabe na cena" (docs/index.html#animacao-lint): a narration word
 * may cross an interior cut by at most this many frames on its shorter side.
 * Whisper word edges are approximate and floor/ceil make neighbouring words
 * share a frame, so a word that only grazes a cut is not a split; the caption
 * shows it in the scene that holds most of it (its anchor frame).
 */
export const NARRATION_CUT_TOLERANCE_FRAMES = 3;

export interface TranscriptWordSnapshot {
  index: number;
  text: string;
  startSeconds: number;
  endSeconds: number;
}

/** Transcript revision as the API hands it to the validator. */
export interface TranscriptSnapshot {
  transcriptRevisionId: string;
  contentHash: string;
  isWordAnalysisCompatible: boolean;
  words: TranscriptWordSnapshot[];
}

export interface NarrationSnapshot {
  narrationRevisionId: string;
  /** null while the narration audio has no transcript yet (audio.narration.transcript_missing). */
  transcriptRevisionId: string | null;
  durationSeconds: number;
}

/**
 * A track of clipforge.track-catalog v1: available = audio file present and a
 * licence note on disk (the vertical-ad Skill rule); duration when measured.
 */
export interface MusicTrackSnapshot {
  trackId: string;
  available: boolean;
  durationSeconds: number | null;
}

/** Everything the validator needs besides the text; built by the API from the database and disk. */
export interface ValidationContext {
  manifest: AnimationManifest;
  transcripts: TranscriptSnapshot[];
  narrations: NarrationSnapshot[];
  assets: { assetId: string; kind: string }[];
  fonts: { file: string; sha256: string }[];
  /** Track catalog; absent = empty (the Studio leaves track checks to the API). */
  tracks?: MusicTrackSnapshot[];
  /**
   * Copied into the composition. The API always supplies all three. Without
   * documentSha256 the validator uses the SHA-256 of the bytes it validated
   * (the UTF-8 encoding of the text, BOM included), like the C# validator.
   * revisionId stays null until the API assigns one. manifestSha256 also stays
   * null: this context carries the parsed manifest, not its bytes (the C#
   * validator falls back to AnimationManifest.Sha256, the hash of the file).
   */
  revisionId?: string | null;
  documentSha256?: string | null;
  manifestSha256?: string | null;
}

export interface ValidationResult {
  valid: boolean;
  issues: ValidationIssue[];
  /** Only present when `valid` is true. */
  composition?: ResolvedComposition;
}

type NarrationState =
  | { status: 'absent' }
  | { status: 'error' }
  | {
      status: 'ok';
      ref: NarrationRef;
      words: ResolvedWord[];
      /** Raw per-word micros, needed by the scene end rule. */
      wordMicros: { start: number; end: number }[];
      audioMicros: number;
    };

type SceneBody =
  | { kind: 'template'; template: EntryRef; props: Record<string, unknown>; layers?: ResolvedLayer[] }
  | { kind: 'layers'; layers: ResolvedLayer[] };

/** Per-scene result; body/id/name/timing are only complete when the scene is valid. */
interface SceneOutcome {
  duration: number | null;
  body?: SceneBody;
  /** The template named, also when its props have an error and there is no body. */
  template?: EntryRef;
  id?: string;
  name?: string;
  timing?: SceneTiming;
  transition: Transition;
}

const CUT: Transition = { kind: 'cut' };

const ROOT_KEYS = ['contract', 'version', 'width', 'height', 'fps', 'brand', 'destination', 'audio', 'data', 'scenes'] as const;
const SCENE_KEYS = ['id', 'name', 'kind', 'template', 'timing', 'props', 'layers', 'transition'] as const;
const LAYER_KEYS = ['id', 'element', 'startFrame', 'endFrame', 'z', 'props'] as const;
const TIMING_KEYS = ['durationFrames', 'wordStart', 'wordEnd', 'tailFrames'] as const;
const NARRATION_KEYS_V1 = ['narrationRevisionId', 'transcriptRevisionId', 'transcriptContentHash'] as const;
const NARRATION_KEYS = [...NARRATION_KEYS_V1, 'captionFixes'] as const;
const AUDIO_KEYS = ['narration', 'music', 'sonify'] as const;
const MUSIC_KEYS = ['trackId', 'volume', 'duckUnderSpeech', 'startSeconds'] as const;
const SONIFY_SOUND_KEYS = ['mode', 'scale', 'waveform', 'minHz', 'maxHz', 'volume'] as const;
const SONIFY_KEYS = ['enabled', ...SONIFY_SOUND_KEYS, 'scenes'] as const;
const SONIFY_SCENE_KEYS = ['scene', ...SONIFY_SOUND_KEYS] as const;

function single(code: string, path: string, message: string, extra: Partial<ValidationIssue> = {}): ValidationResult {
  return { valid: false, issues: [{ severity: 'error', code, path, message, ...extra }] };
}

/** Validates the document text (or raw bytes) against the context. */
export function validateDocument(input: string | Uint8Array, context: ValidationContext): ValidationResult {
  let text: string;
  let encoded: Uint8Array;
  if (typeof input === 'string') {
    // A lone surrogate cannot be encoded as UTF-8: the C# entry point fails
    // the same text before parsing, wherever the surrogate is.
    if (!isWellFormedUtf16(input)) return single('json.invalid', '', 'O texto contém UTF-16 inválido (surrogate isolado).');
    text = input;
    encoded = new TextEncoder().encode(input);
  } else {
    const decoded = decodeUtf8(input);
    if (decoded === null) return single('json.invalid', '', 'O documento não é UTF-8 válido.');
    text = decoded;
    encoded = input;
  }
  // The limit applies after an optional UTF-8 BOM, as in C#.
  const hasBom = encoded.length >= 3 && encoded[0] === 0xef && encoded[1] === 0xbb && encoded[2] === 0xbf;
  const bytes = encoded.length - (hasBom ? 3 : 0);
  if (bytes > MAX_DOCUMENT_BYTES) {
    // The catalog has no dedicated code for the size limit; json.invalid is the
    // closest "cannot be read" error and also stops validation.
    return single('json.invalid', '', `O documento tem ${bytes} bytes; o máximo é ${MAX_DOCUMENT_BYTES} (2 MiB).`, {
      expected: MAX_DOCUMENT_BYTES,
      actual: bytes,
    });
  }

  const parsed = parseJson(text);
  if (!parsed.ok) return single(parsed.error.code, parsed.error.path, parsed.error.message);
  // The hash covers the bytes as received, BOM included (the API stores them unchanged).
  return new DocumentValidator(context, () => sha256Hex(encoded)).run(parsed.root);
}

class DocumentValidator {
  private readonly issues = new IssueList();
  private readonly read = new Reader(this.issues);
  private readonly context: ValidationContext;
  /** The catalogue as the format of the document sees it (manifest/entry-formats.ts). */
  private templates: Map<string, CatalogEntry[]>;
  private elements: Map<string, CatalogEntry[]>;
  private brandColors: Set<string> | null = null;
  private brandSurfaces: readonly string[] | null = null;
  /** Version as written; decides the audio members and the composition shape. */
  private version: DocumentVersion = DOCUMENT_VERSION;
  /** Format as written, or the nearest one when the size is refused, so the other errors still make sense. */
  private format: FrameFormat = frameFormat();
  private narration: NarrationState = { status: 'absent' };
  private music: ResolvedMusic | null = null;
  private musicTrack: MusicTrackSnapshot | null = null;
  private sonify: ResolvedSonify | null = null;
  /** What audio.sonify.scenes names, checked when the scenes are known. */
  private readonly sonifyScenes: { path: string; id: string }[] = [];
  /** Of the scene being read, for the messages about its props. */
  private sceneName: string | undefined;
  /**
   * First occurrence wins for dataRef when an id repeats (the repeat is an
   * error). null when data is present but not an array: the dataRef lookups
   * are then suppressed, since the data error already explains them.
   */
  private dataIds: Set<string> | null = new Set<string>();
  private readonly usedDataIds = new Set<string>();
  /** Good track props of the whole document, for their warnings. */
  private readonly tracks: (Omit<PlacedWobble, 'wobble'> & { track: Track })[] = [];
  private readonly assets: Map<string, string>;
  private readonly documentHash: () => string;

  constructor(context: ValidationContext, documentHash: () => string) {
    this.context = context;
    this.documentHash = documentHash;
    this.templates = groupEntries(context.manifest.templates);
    this.elements = groupEntries(context.manifest.elements);
    this.assets = new Map(context.assets.map((asset) => [asset.assetId.toLowerCase(), asset.kind]));
  }

  run(root: JsonNode): ValidationResult {
    if (root.kind !== 'object') {
      return single('schema.type', '', 'A raiz do documento precisa ser um objeto JSON.', { expected: 'object', actual: root.kind });
    }

    // contract and version end validation with a single error: nothing else
    // can be interpreted if the document is of another contract or version.
    const stop = this.checkContract(root);
    if (stop) return stop;

    this.read.closed(root, '', this.version === 1 ? ROOT_KEYS.filter((key) => key !== 'destination') : ROOT_KEYS);

    const width = this.read.integer(root, 'width', '', { required: true });
    const height = this.read.integer(root, 'height', '', { required: true });
    const fps = this.read.integer(root, 'fps', '', { required: true });
    this.checkSize(width, height);
    if (fps !== undefined && fps !== DOCUMENT_FPS) this.formatError('fps', fps, DOCUMENT_FPS);

    const brand = this.checkBrand(root);
    const destination = this.version === 1 ? undefined : this.read.enumeration(root, 'destination', '', DESTINATIONS);
    if (destination === 'ad' && this.format.name !== 'vertical') {
      this.issues.error('constraint.size_unsupported', '/destination', `destination "ad" só existe na vertical: a área livre de anúncio foi medida em telas de celular em pé.`, {
        expected: frameSize(frameFormat()),
        actual: frameSize(this.format),
        hint: 'Tire destination do documento horizontal, ou faça o anúncio em 1080 × 1920.',
      });
    }
    this.checkAudio(root);
    const data = this.checkData(root);
    const scenes = this.checkScenes(root);
    this.checkSonifyScenes(scenes ?? []);

    const total = scenes?.every((s) => s.duration !== null)
      ? scenes.reduce((sum, s) => sum + (s.duration ?? 0), 0)
      : null;
    if (total !== null) this.checkTotals(total, scenes ?? []);

    if (this.issues.errorCount === 0 && total !== null) this.computeWarnings(total, data.nodes, scenes ?? []);

    const valid = this.issues.errorCount === 0;
    const result: ValidationResult = { valid, issues: this.issues.items };
    if (valid && total !== null && scenes && brand !== undefined) {
      result.composition = this.buildComposition(total, brand, destination, data.series, scenes);
    }
    return result;
  }

  private checkContract(root: JsonObjectNode): ValidationResult | null {
    const contract = root.map.get('contract');
    if (contract === undefined) return single('schema.required', '/contract', 'O campo obrigatório "contract" está ausente.');
    if (contract.kind !== 'string') return single('schema.type', '/contract', 'contract precisa ser string.', { expected: 'string', actual: contract.kind });
    if (contract.value !== DOCUMENT_CONTRACT) {
      return single('document.contract_unsupported', '/contract', `Contrato não suportado: "${contract.value}".`, {
        expected: DOCUMENT_CONTRACT,
        actual: contract.value,
      });
    }
    const version = root.map.get('version');
    if (version === undefined) return single('schema.required', '/version', 'O campo obrigatório "version" está ausente.');
    if (version.kind !== 'number') return single('schema.type', '/version', 'version precisa ser número.', { expected: 'integer', actual: version.kind });
    // v1 stays readable: revisions saved before v2 validate and render exactly as before.
    if (!(DOCUMENT_VERSIONS as readonly number[]).includes(version.value)) {
      return single('document.version_unsupported', '/version', `Versão não suportada: ${version.raw}; existem as versões 1 e 2.`, {
        expected: [...DOCUMENT_VERSIONS],
        actual: version.raw,
      });
    }
    this.version = version.value as DocumentVersion;
    return null;
  }

  /**
   * The document is in the format with more of its two measures, the vertical when they tie, and only the measure that
   * differs is an error: 1920 × 1200 is a horizontal with a wrong height. A measure that is missing or is no integer has
   * its own error and does not count.
   */
  private checkSize(width: number | undefined, height: number | undefined): void {
    const matches = (format: FrameFormat) => Number(width === format.width) + Number(height === format.height);
    this.format = documentFormats(this.version).reduce((best, format) => (matches(format) > matches(best) ? format : best), frameFormat());
    if (this.format.name !== 'vertical') {
      const seen = (entries: CatalogEntry[]) => groupEntries(entries.map((entry) => entryForFormat(entry, this.format.name)));
      this.templates = seen(this.context.manifest.templates);
      this.elements = seen(this.context.manifest.elements);
    }
    if (width !== undefined && width !== this.format.width) this.formatError('width', width, this.format.width);
    if (height !== undefined && height !== this.format.height) this.formatError('height', height, this.format.height);
  }

  private formatError(field: string, value: number, expected: number): void {
    const sizes = documentFormats(this.version).map(frameSize).join(' ou ');
    this.issues.error('document.format_unsupported', `/${field}`, `${field} precisa ser ${expected}: o documento v${this.version} é ${sizes}, a 30 fps.`, {
      expected,
      actual: value,
    });
  }

  private checkBrand(root: JsonObjectNode): string | undefined {
    const id = this.read.string(root, 'brand', '', { required: true, minLength: 1, maxLength: 64, format: (v) => SLUG_PATTERN.test(v), formatName: 'slug' });
    if (id === undefined) return undefined;
    const brand = this.context.manifest.brands.find((b) => b.id === id);
    if (!brand) {
      this.issues.error('brand.not_found', '/brand', `A marca "${id}" não existe no manifesto.`, {
        expected: this.context.manifest.brands.map((b) => b.id),
        actual: id,
      });
      return undefined;
    }
    this.brandColors = new Set(Object.keys(brand.colors));
    this.brandSurfaces = brand.surfaces ?? null;
    // Every font file of the brand must be on disk with the same hash. There is
    // no fallback family: a missing font fails instead of rendering in Arial.
    const reported = new Set<string>();
    for (const font of brand.fonts) {
      const present = this.context.fonts.some(
        (f) => f.file === font.file && f.sha256.toLowerCase() === font.sha256.toLowerCase(),
      );
      if (!present && !reported.has(font.file)) {
        reported.add(font.file);
        this.issues.error('brand.font_missing', '/brand', `A fonte ${font.file} da marca está ausente ou com outro hash.`, {
          expected: font.sha256,
          actual: font.file,
        });
      }
    }
    return id;
  }

  private checkAudio(root: JsonObjectNode): void {
    if (!root.map.has('audio')) return; // absent: word scenes report requires_narration
    // From here any problem leaves the narration in error, which makes word
    // scenes unresolvable without errors of their own (they would only repeat
    // the narration error). audio without narration is such a problem too.
    this.narration = { status: 'error' };
    const audio = this.read.object(root.map.get('audio'), '/audio');
    if (!audio) return;
    if (this.version === 1) {
      // v1 (read compatibility): audio is exactly { narration }. An unknown
      // sibling (music, sonify) is reported but does not invalidate the narration.
      this.read.closed(audio, '/audio', ['narration']);
      const node = this.read.required(audio, 'narration', '/audio');
      if (node === undefined) return;
      this.checkNarration(node);
      return;
    }
    // v2: narration, music and sonify are optional and independent; an error in
    // one does not suppress the checks of the others.
    this.read.closed(audio, '/audio', AUDIO_KEYS);
    const narrationNode = audio.map.get('narration');
    if (narrationNode !== undefined) this.checkNarration(narrationNode);
    else this.narration = { status: 'absent' };
    const musicNode = audio.map.get('music');
    if (musicNode !== undefined) this.checkMusic(musicNode);
    const sonifyNode = audio.map.get('sonify');
    if (sonifyNode !== undefined) this.checkSonify(sonifyNode);
  }

  private checkNarration(node: JsonNode): void {
    const narration = this.read.object(node, '/audio/narration');
    if (!narration) return;
    const path = '/audio/narration';
    // Any error inside narration itself (unknown property included) stops here.
    const errors = this.issues.errorCount;
    this.read.closed(narration, path, this.version === 1 ? NARRATION_KEYS_V1 : NARRATION_KEYS);
    const fixes = this.version === 1 ? [] : readCaptionFixes(this.read, narration, path);
    const uuid = { required: true, format: isUuid, formatName: 'UUID' };
    const narrationId = this.read.string(narration, 'narrationRevisionId', path, uuid);
    const transcriptId = this.read.string(narration, 'transcriptRevisionId', path, uuid);
    const hash = this.read.string(narration, 'transcriptContentHash', path, {
      required: true,
      format: (v) => SHA256_PATTERN.test(v),
      formatName: 'SHA-256 hexadecimal minúsculo',
    });
    if (this.issues.errorCount !== errors || narrationId === undefined || transcriptId === undefined || hash === undefined) return;

    // Lookups run in a fixed order and stop at the first failure: each one is
    // only meaningful when the previous passed: not_found, transcript_missing
    // (the narration audio has no transcript yet, so there is nothing to compare
    // with), transcript_mismatch, transcript_not_found, hash, no word timestamps.
    // Same order as the C# validator.
    const known = this.context.narrations.find((n) => sameUuid(n.narrationRevisionId, narrationId));
    if (!known) {
      this.issues.error('audio.narration.not_found', `${path}/narrationRevisionId`, `A narração ${narrationId} não existe.`, { actual: narrationId });
      return;
    }
    if (known.transcriptRevisionId === null) {
      this.issues.error(
        'audio.narration.transcript_missing',
        `${path}/transcriptRevisionId`,
        'A narração ainda não tem uma revisão de transcrição do próprio áudio.',
        { actual: transcriptId },
      );
      return;
    }
    if (!sameUuid(known.transcriptRevisionId, transcriptId)) {
      this.issues.error(
        'audio.narration.transcript_mismatch',
        `${path}/transcriptRevisionId`,
        'A transcrição não é a vinculada à narração.',
        { expected: known.transcriptRevisionId, actual: transcriptId },
      );
      return;
    }
    const transcript = this.context.transcripts.find((t) => sameUuid(t.transcriptRevisionId, transcriptId));
    if (!transcript) {
      this.issues.error('audio.narration.transcript_not_found', `${path}/transcriptRevisionId`, `A revisão de transcrição ${transcriptId} não existe.`, {
        actual: transcriptId,
      });
      return;
    }
    if (transcript.contentHash.toLowerCase() !== hash) {
      this.issues.error('audio.narration.transcript_hash_mismatch', `${path}/transcriptContentHash`, 'O hash não é o registrado na revisão de transcrição.', {
        expected: transcript.contentHash.toLowerCase(),
        actual: hash,
      });
      return;
    }
    if (!transcript.isWordAnalysisCompatible || transcript.words.length === 0) {
      this.issues.error('audio.narration.transcript_incompatible', `${path}/transcriptRevisionId`, 'A transcrição não tem palavras com tempo.');
      return;
    }
    checkCaptionFixRange(this.issues, fixes, transcript.words.length);
    const written = new Map(fixes.map(({ word, text }) => [word, text]));
    const words: ResolvedWord[] = [];
    const wordMicros: { start: number; end: number }[] = [];
    for (const word of transcript.words) {
      const frames = wordFrames(word.startSeconds, word.endSeconds);
      words.push({ index: word.index, text: written.has(word.index) ? (written.get(word.index) ?? '') : word.text, ...frames });
      wordMicros.push({ start: secondsToMicroseconds(word.startSeconds), end: secondsToMicroseconds(word.endSeconds) });
    }
    this.narration = {
      status: 'ok',
      ref: { narrationRevisionId: narrationId, transcriptRevisionId: transcriptId, transcriptContentHash: hash },
      words,
      wordMicros,
      audioMicros: secondsToMicroseconds(known.durationSeconds),
    };
  }

  private checkMusic(node: JsonNode): void {
    const path = '/audio/music';
    const music = this.read.object(node, path);
    if (!music) return;
    // Any error inside music stops its lookups.
    const errors = this.issues.errorCount;
    this.read.closed(music, path, MUSIC_KEYS);
    const trackId = this.read.string(music, 'trackId', path, { required: true, minLength: 1, maxLength: MUSIC_TRACK_ID_MAX_LENGTH });
    const volume = this.read.number(music, 'volume', path, { min: 0, max: 1 }) ?? MUSIC_DEFAULTS.volume;
    const duck = this.read.boolean(music, 'duckUnderSpeech', path) ?? MUSIC_DEFAULTS.duckUnderSpeech;
    const start = this.read.number(music, 'startSeconds', path, { min: 0, max: MUSIC_MAX_START_SECONDS }) ?? MUSIC_DEFAULTS.startSeconds;
    if (this.issues.errorCount !== errors || trackId === undefined) return;
    // Fixed order, same as C#: track_not_found, track_unavailable, start_after_end.
    const tracks = this.context.tracks ?? [];
    const track = tracks.find((t) => t.trackId === trackId);
    if (!track) {
      this.issues.error('audio.music.track_not_found', `${path}/trackId`, `A faixa "${trackId}" não existe no catálogo de trilhas.`, {
        expected: tracks.filter((t) => t.available).map((t) => t.trackId),
        actual: trackId,
      });
      return;
    }
    if (!track.available) {
      this.issues.error('audio.music.track_unavailable', `${path}/trackId`, `A faixa "${trackId}" não pode ser mixada (sem nota de licença ou sem o arquivo de áudio).`, {
        actual: trackId,
      });
      return;
    }
    if (track.durationSeconds !== null && start >= track.durationSeconds) {
      this.issues.error('audio.music.start_after_end', `${path}/startSeconds`, `startSeconds = ${start} não é menor que a duração da faixa (${track.durationSeconds} s).`, {
        expected: { lessThan: track.durationSeconds },
        actual: start,
      });
      return;
    }
    this.music = { trackId, volume, duckUnderSpeech: duck, startSeconds: start };
    this.musicTrack = track;
  }

  private checkSonify(node: JsonNode): void {
    const path = '/audio/sonify';
    const sonify = this.read.object(node, path);
    if (!sonify) return;
    const errors = this.issues.errorCount;
    this.read.closed(sonify, path, SONIFY_KEYS);
    const enabled = this.read.boolean(sonify, 'enabled', path, true) ?? false;
    const sound = this.sonifySound(sonify, path, SONIFY_DEFAULTS);
    if (this.issues.errorCount !== errors || !sound) return;
    const list = sonify.map.get('scenes');
    const scenes = list === undefined ? undefined : this.sonifyOwnSounds(list, `${path}/scenes`, sound);
    if (enabled && this.issues.errorCount === errors) this.sonify = { ...sound, ...(scenes && { scenes }) };
  }

  /** A scene with its own sound says only what changes; the rest is the document's. */
  private sonifyOwnSounds(node: JsonNode, path: string, inherited: SonifySound): ResolvedSonify['scenes'] {
    const list = this.read.array(node, path);
    if (!list) return undefined;
    if (list.items.length < 1 || list.items.length > SONIFY_SCENES_MAX) {
      this.issues.error('schema.range', path, `audio.sonify.scenes aceita de 1 a ${SONIFY_SCENES_MAX} cenas; veio ${list.items.length}.`, { expected: { min: 1, max: SONIFY_SCENES_MAX }, actual: list.items.length });
      return undefined;
    }
    return list.items.flatMap((entry, i) => {
      const itemPath = `${path}/${i}`;
      const item = this.read.object(entry, itemPath);
      if (!item) return [];
      this.read.closed(item, itemPath, SONIFY_SCENE_KEYS);
      const scene = this.read.string(item, 'scene', itemPath, { required: true });
      const sound = this.sonifySound(item, itemPath, inherited);
      if (scene !== undefined) this.sonifyScenes.push({ path: `${itemPath}/scene`, id: scene });
      return scene === undefined || !sound ? [] : [{ scene, ...sound }];
    });
  }

  /** Also when the Sonify is off: the reference is wrong either way. */
  private checkSonifyScenes(scenes: SceneOutcome[]): void {
    const named = new Set<string>();
    for (const { path, id } of this.sonifyScenes) {
      const known = scenes.some((scene) => scene.id?.toLowerCase() === id.toLowerCase() && scene.template && isSonifiedTemplate(scene.template));
      if (!known || named.has(id.toLowerCase())) {
        this.issues.error('audio.sonify.scene_invalid', path, known ? `A cena ${id} já tem um som em audio.sonify.scenes.` : `"${id}" não é o id de uma cena data-sound.* deste documento.`, { actual: id });
      }
      named.add(id.toLowerCase());
    }
  }

  private sonifySound(node: JsonObjectNode, path: string, inherited: SonifySound): SonifySound | undefined {
    const errors = this.issues.errorCount;
    const mode = this.read.enumeration(node, 'mode', path, SONIFY_MODES) ?? inherited.mode;
    const scale = this.read.enumeration(node, 'scale', path, SONIFY_SCALES) ?? inherited.scale;
    const waveform = this.read.enumeration(node, 'waveform', path, SONIFY_WAVEFORMS) ?? inherited.waveform;
    const minHz = this.read.number(node, 'minHz', path, SONIFY_HZ_RANGE) ?? inherited.minHz;
    const maxHz = this.read.number(node, 'maxHz', path, SONIFY_HZ_RANGE) ?? inherited.maxHz;
    const volume = this.read.number(node, 'volume', path, { min: 0, max: 1 }) ?? inherited.volume;
    if (this.issues.errorCount !== errors) return undefined;
    // With the defaults applied, also when enabled is false (the range is invalid either way).
    if (maxHz <= minHz) {
      this.issues.error('audio.sonify.frequency_range_inverted', path, `maxHz (${maxHz}) precisa ser maior que minHz (${minHz}), com os padrões aplicados.`, {
        expected: { minHz, maxHzGreaterThan: minHz },
        actual: maxHz,
      });
      return undefined;
    }
    return { mode, scale, waveform, minHz, maxHz, volume };
  }

  private checkData(root: JsonObjectNode): { nodes: (JsonObjectNode | undefined)[]; series: ResolvedDataSeries[] } {
    const nodes: (JsonObjectNode | undefined)[] = [];
    const series: ResolvedDataSeries[] = [];
    const list = this.read.array(root.map.get('data'), '/data');
    if (!list) {
      if (root.map.has('data')) this.dataIds = null;
      return { nodes, series };
    }
    const dataIds = new Set<string>();
    this.dataIds = dataIds;
    this.read.arrayLength(list, '/data', 0, MAX_SERIES);
    list.items.forEach((item, i) => {
      const path = `/data/${i}`;
      const node = this.read.object(item, path);
      nodes.push(node);
      if (!node) return;
      this.read.closed(node, path, ['id', 'label', 'unit', 'curve', 'points', 'source']);
      const id = this.read.string(node, 'id', path, { required: true, minLength: 1, maxLength: 64, format: (v) => SLUG_PATTERN.test(v), formatName: 'slug' });
      if (id !== undefined) {
        if (dataIds.has(id)) {
          this.issues.error('schema.duplicate', `${path}/id`, `A série "${id}" já foi declarada.`, { actual: id });
        } else {
          dataIds.add(id);
        }
      }
      this.read.string(node, 'label', path, { required: true, minLength: 1, maxLength: 80 });
      this.read.string(node, 'unit', path, { maxLength: 24 });
      this.read.enumeration(node, 'curve', path, ['linear', 'step'] as const);
      this.checkPoints(node, path);
      const source = this.read.object(this.read.required(node, 'source', path), `${path}/source`);
      if (source) {
        const sourcePath = `${path}/source`;
        const hasOrigin = this.hasOrigin(node);
        // An unreadable origin leaves nobody knowing which fields it wants: only the origin is an error then.
        const wrongOrigin = !hasOrigin && this.version >= 2 && source.map.has('origin');
        const fields = hasOrigin ? ['origin', 'note'] : wrongOrigin ? ['url', 'origin', 'note'] : ['url'];
        this.read.closed(source, sourcePath, ['publisher', 'title', ...fields, 'accessedAt']);
        this.read.string(source, 'publisher', sourcePath, { required: true, minLength: 1, maxLength: 120 });
        this.read.string(source, 'title', sourcePath, { maxLength: 200 });
        if (hasOrigin) {
          this.read.string(source, 'note', sourcePath, { required: true, minLength: 1, maxLength: MAX_SOURCE_NOTE });
        } else if (wrongOrigin) {
          this.read.enumeration(source, 'origin', sourcePath, SOURCE_ORIGINS);
        } else {
          this.read.string(source, 'url', sourcePath, {
            required: true,
            minLength: 1,
            maxLength: 2048,
            format: (v) => HTTP_URL_PATTERN.test(v),
            formatName: 'URL http ou https absoluta',
          });
        }
        this.read.string(source, 'accessedAt', sourcePath, { required: true, format: isCalendarDate, formatName: 'AAAA-MM-DD' });
      }
      // Only used when the whole document is valid.
      const plain = toPlain(node) as Record<string, unknown>;
      series.push({
        id: plain.id as string,
        label: plain.label as string,
        ...(plain.unit !== undefined ? { unit: plain.unit as string } : {}),
        curve: (plain.curve as 'linear' | 'step' | undefined) ?? 'linear',
        points: plain.points as [number, number][],
        source: plain.source as ResolvedDataSeries['source'],
      });
    });
    return { nodes, series };
  }

  /** Whether the series says, with a word this version knows, that its source is not a web page. */
  private hasOrigin(series: JsonObjectNode): boolean {
    const source = series.map.get('source');
    const origin = this.version >= 2 && source?.kind === 'object' ? source.map.get('origin') : undefined;
    return origin?.kind === 'string' && (SOURCE_ORIGINS as readonly string[]).includes(origin.value);
  }

  private checkPoints(series: JsonObjectNode, path: string): void {
    const pointsPath = `${path}/points`;
    const points = this.read.array(this.read.required(series, 'points', path), pointsPath);
    if (!points) return;
    this.read.arrayLength(points, pointsPath, this.hasOrigin(series) ? MIN_POINTS_WITH_ORIGIN : MIN_POINTS, MAX_POINTS);
    // A malformed point stays out of the x comparison, which uses the previous
    // well-formed point. One issue per violation.
    let previousX: number | null = null;
    points.items.forEach((point, k) => {
      const pointPath = `${pointsPath}/${k}`;
      const pair = this.read.array(point, pointPath);
      if (!pair) return;
      if (pair.items.length !== 2) {
        this.read.arrayLength(pair, pointPath, 2, 2);
        return;
      }
      let wellFormed = true;
      pair.items.forEach((value, j) => {
        if (value.kind !== 'number' || !value.finite) {
          this.read.typeError(value, `${pointPath}/${j}`, 'number');
          wellFormed = false;
        }
      });
      if (!wellFormed) return;
      const x = (pair.items[0] as Extract<JsonNode, { kind: 'number' }>).value;
      if (previousX !== null && x <= previousX) {
        this.issues.error('data.x_not_increasing', `${pointPath}/0`, `x = ${x} não é maior que o x anterior (${previousX}).`, {
          expected: `> ${previousX}`,
          actual: x,
        });
      }
      previousX = x;
    });
  }

  private checkScenes(root: JsonObjectNode): SceneOutcome[] | null {
    const list = this.read.array(this.read.required(root, 'scenes', ''), '/scenes');
    if (!list) return null;
    this.read.arrayLength(list, '/scenes', 1, MAX_SCENES[this.format.name]);
    if (list.items.length === 0) return null;

    const sceneIds = new Set<string>();
    const sceneNames = new Set<string>();
    const layerIds = new Set<string>();
    const outcomes: SceneOutcome[] = [];
    // Start of the current scene; null once a previous scene has no duration.
    let cursor: number | null = 0;
    let previousWordEnd: number | null = null;

    list.items.forEach((item, i) => {
      const path = `/scenes/${i}`;
      const scene = this.read.object(item, path);
      if (!scene) {
        outcomes.push({ duration: null, transition: CUT });
        cursor = null;
        return;
      }
      this.read.closed(scene, path, SCENE_KEYS);

      const id = this.read.string(scene, 'id', path, { required: true, format: isUuid, formatName: 'UUID não nulo' });
      if (id !== undefined) {
        if (sceneIds.has(id.toLowerCase())) this.issues.error('schema.duplicate', `${path}/id`, `O id de cena ${id} se repete.`, { actual: id });
        sceneIds.add(id.toLowerCase());
      }
      const name = this.read.string(scene, 'name', path, {
        required: true,
        minLength: 1,
        maxLength: 80,
        format: (v) => v.trim().length > 0,
        formatName: 'texto que não seja só espaços',
      });
      if (name !== undefined) {
        if (sceneNames.has(name)) this.issues.error('schema.duplicate', `${path}/name`, `O nome de cena "${name}" se repete.`, { actual: name });
        sceneNames.add(name);
      }
      const kind = this.read.enumeration(scene, 'kind', path, ['template', 'layers'] as const, true);
      if (kind === 'template') {
        // v2 takes layers over a template (docs/index.html#animacao-documento).
        if (this.version < 2 && scene.map.has('layers')) this.kindMismatch(`${path}/layers`, 'layers', kind);
        this.read.required(scene, 'template', path);
        this.read.required(scene, 'props', path);
      } else if (kind === 'layers') {
        if (scene.map.has('template')) this.kindMismatch(`${path}/template`, 'template', kind);
        if (scene.map.has('props')) this.kindMismatch(`${path}/props`, 'props', kind);
        this.read.required(scene, 'layers', path);
      }
      const transition = this.checkTransition(scene, path, i);

      const timing = this.resolveTiming(scene, path, cursor, previousWordEnd);
      if (timing.wordEnd !== undefined) previousWordEnd = timing.wordEnd;
      const duration = timing.duration;
      if (i > 0 && transition.kind !== 'cut' && duration !== null && transition.durationFrames >= duration) {
        // One frame of the scene alone is the least: it is also the frame the next transition holds.
        this.issues.error('transition.too_long', `${path}/transition/durationFrames`, `A transição tem ${transition.durationFrames} quadros e a cena, ${duration}: a cena nunca apareceria sozinha.`, {
          expected: { max: duration - 1 },
          actual: transition.durationFrames,
          hint: 'Encurte a transição ou alongue a cena.',
        });
      }

      let body: SceneBody | undefined;
      let template: EntryRef | undefined;
      this.sceneName = name;
      const layers = scene.map.has('layers') && (kind === 'layers' || (kind === 'template' && this.version >= 2))
        ? this.checkLayers(scene, path, duration, layerIds, cursor) : undefined;
      if (kind === 'template' && scene.map.has('template')) {
        // An unknown template suppresses the props and duration-rule checks.
        const entry = this.lookupEntry(scene, 'template', path, this.templates);
        if (entry) {
          template = { id: entry.id, version: entry.version };
          body = this.checkTemplateScene(entry, scene, path, duration, timing.written, cursor);
        }
        if (body?.kind === 'template' && layers) body.layers = layers;
      } else if (layers && kind === 'layers') {
        body = { kind, layers };
      }
      outcomes.push({ duration, body, template, id, name, timing: timing.written, transition });
      cursor = cursor !== null && duration !== null ? cursor + duration : null;
    });
    return outcomes;
  }

  private kindMismatch(path: string, field: string, kind: string): void {
    this.issues.error('scene.kind_field_mismatch', path, `Cena "${kind}" não aceita o campo "${field}".`, {
      hint: 'template exige template e props; layers exige layers.',
    });
  }

  /** The resolved transition; `cut` when absent or when it has an error (the document is refused anyway). */
  private checkTransition(scene: JsonObjectNode, scenePath: string, index: number): Transition {
    const path = `${scenePath}/transition`;
    const node = this.read.object(scene.map.get('transition'), path);
    if (!node) return CUT;
    if (this.version < 2) {
      this.read.closed(node, path, ['kind']);
      this.read.enumeration(node, 'kind', path, ['cut'] as const, true);
      return CUT;
    }
    const kind = this.read.enumeration(node, 'kind', path, TRANSITION_KINDS, true);
    const directed = kind === undefined || DIRECTED_TRANSITIONS.includes(kind);
    // Without a kind nobody knows which fields belong: only what no kind has is reported.
    this.read.closed(node, path, kind === 'cut' ? ['kind'] : ['kind', 'durationFrames', 'curve', ...(directed ? ['direction'] : [])]);
    if (kind === undefined || kind === 'cut') return CUT;
    if (index === 0) {
      this.issues.error('transition.first_scene', `${path}/kind`, 'A primeira cena não tem cena anterior de onde vir.', {
        expected: 'cut',
        actual: kind,
        hint: 'Tire transition da primeira cena; a entrada dela se anima com os próprios elementos.',
      });
    }
    const durationFrames = this.read.integer(node, 'durationFrames', path, { required: true, ...TRANSITION_FRAMES });
    const curve = this.read.enumeration(node, 'curve', path, TRANSITION_CURVES) ?? TRANSITION_DEFAULTS.curve;
    const direction = directed ? (this.read.enumeration(node, 'direction', path, TRANSITION_DIRECTIONS) ?? TRANSITION_DEFAULTS.direction) : undefined;
    if (durationFrames === undefined) return CUT;
    return { kind, durationFrames, curve, ...(direction ? { direction } : {}) };
  }

  /**
   * Resolves the scene duration. Returns duration null when the timing has an
   * error or depends on something unresolved (unknown start, narration error);
   * without duration, the checks that need it are skipped.
   */
  private resolveTiming(
    scene: JsonObjectNode,
    path: string,
    start: number | null,
    previousWordEnd: number | null,
  ): { duration: number | null; written?: SceneTiming; wordEnd?: number } {
    const timingPath = `${path}/timing`;
    const node = scene.map.get('timing');
    if (node === undefined) {
      this.issues.error('scene.timing.missing', timingPath, 'A cena não tem timing.', {
        hint: 'Use { "durationFrames": n } ou { "wordStart": i, "wordEnd": j }.',
      });
      return { duration: null };
    }
    const timing = this.read.object(node, timingPath);
    if (!timing) return { duration: null };
    // Any error inside timing (an unknown property included) leaves the scene
    // without a duration and out of the word-order comparison.
    const errors = this.issues.errorCount;
    this.read.closed(timing, timingPath, this.version === 1 ? TIMING_KEYS.filter((key) => key !== 'tailFrames') : TIMING_KEYS);
    const hasDuration = timing.map.has('durationFrames');
    const hasStart = timing.map.has('wordStart');
    const hasEnd = timing.map.has('wordEnd');

    if (hasDuration && (hasStart || hasEnd)) {
      this.issues.error('scene.timing.ambiguous', timingPath, 'durationFrames não pode vir junto de wordStart/wordEnd.');
      return { duration: null };
    }
    if (!hasDuration && !hasStart && !hasEnd) {
      this.issues.error('scene.timing.missing', timingPath, 'timing não tem durationFrames nem wordStart/wordEnd.');
      return { duration: null };
    }
    const hasTail = this.version >= 2 && timing.map.has('tailFrames');
    if (hasDuration && hasTail) {
      this.issues.error('scene.timing.ambiguous', timingPath, 'tailFrames só acompanha wordStart e wordEnd.');
      return { duration: null };
    }
    if (hasDuration) {
      const frames = this.read.integer(timing, 'durationFrames', timingPath, { min: 1, max: this.format.maxFrames });
      if (frames === undefined || this.issues.errorCount !== errors) return { duration: null };
      return { duration: frames, written: { durationFrames: frames } };
    }
    for (const missing of ['wordStart', 'wordEnd'] as const) {
      if (!timing.map.has(missing)) {
        this.issues.error('scene.timing.incomplete', `${timingPath}/${missing}`, `Falta ${missing}: o intervalo de palavras precisa dos dois índices.`);
      }
    }
    const wordStart = hasStart ? this.read.integer(timing, 'wordStart', timingPath, { min: 0, max: INT32_MAX }) : undefined;
    const wordEnd = hasEnd ? this.read.integer(timing, 'wordEnd', timingPath, { min: 0, max: INT32_MAX }) : undefined;
    const tailFrames = hasTail ? this.read.integer(timing, 'tailFrames', timingPath, { min: 0, max: this.format.maxFrames }) : undefined;
    // requires_narration does not depend on the indexes: it is reported next to
    // an incomplete or malformed pair.
    if (this.narration.status === 'absent') {
      this.issues.error('scene.timing.requires_narration', timingPath, 'Timing por palavras exige audio.narration.');
      return { duration: null };
    }
    // A narration error makes word scenes unresolvable, without extra errors here.
    // The checks below need the words, so they also wait for usable indexes.
    if (this.narration.status === 'error' || wordStart === undefined || wordEnd === undefined || this.issues.errorCount !== errors) {
      return { duration: null };
    }

    const lastIndex = this.narration.words.length - 1;
    let outOfRange = false;
    for (const [field, value] of [['wordStart', wordStart], ['wordEnd', wordEnd]] as const) {
      if (value > lastIndex) {
        this.issues.error('scene.timing.word_out_of_range', `${timingPath}/${field}`, `O índice ${value} passa da última palavra (${lastIndex}).`, {
          expected: { max: lastIndex },
          actual: value,
        });
        outOfRange = true;
      }
    }
    if (outOfRange) return { duration: null };
    if (wordEnd < wordStart) {
      this.issues.error('scene.timing.word_range_inverted', timingPath, `wordEnd (${wordEnd}) é menor que wordStart (${wordStart}).`);
      return { duration: null };
    }
    // From here the indexes are usable: this scene becomes the reference of the
    // next word-order check even when its own order or start fails.
    if (previousWordEnd !== null && wordStart <= previousWordEnd) {
      this.issues.error('scene.timing.words_out_of_order', `${timingPath}/wordStart`, `wordStart (${wordStart}) precisa passar do wordEnd da cena anterior por palavras (${previousWordEnd}).`, {
        expected: `> ${previousWordEnd}`,
        actual: wordStart,
      });
      return { duration: null, wordEnd };
    }
    const written: SceneTiming = { wordStart, wordEnd, ...(tailFrames === undefined ? {} : { tailFrames }) };
    // Scene end = max(ceil(end of wordEnd), floor(start of wordStart) + 1) + tailFrames.
    const firstWordFrame = microsecondsToFrameFloor(this.narration.wordMicros[wordStart].start);
    const end = Math.max(microsecondsToFrameCeil(this.narration.wordMicros[wordEnd].end), firstWordFrame + 1) + (tailFrames ?? 0);
    if (start === null) return { duration: null, wordEnd };
    if (start > firstWordFrame) {
      this.issues.error(
        'scene.timing.starts_after_first_word',
        `${timingPath}/wordStart`,
        `As cenas anteriores terminam no quadro ${start}, depois do início da palavra ${wordStart} (quadro ${firstWordFrame}).`,
        { expected: firstWordFrame, actual: start },
      );
      return { duration: null, wordEnd };
    }
    return { duration: end - start, written, wordEnd };
  }

  private lookupEntry(
    scene: JsonObjectNode,
    field: 'template' | 'element',
    path: string,
    registry: Map<string, CatalogEntry[]>,
  ): CatalogEntry | null {
    const refPath = `${path}/${field}`;
    const ref = this.read.object(scene.map.get(field), refPath);
    if (!ref) return null;
    this.read.closed(ref, refPath, ['id', 'version']);
    const id = this.read.string(ref, 'id', refPath, {
      required: true,
      minLength: 1,
      maxLength: 64,
      format: (v) => ENTRY_ID_PATTERN.test(v),
      formatName: 'id de catálogo',
    });
    const version = this.read.integer(ref, 'version', refPath, { required: true, min: 1, max: INT32_MAX });
    if (id === undefined || version === undefined) return null;
    const candidates = registry.get(id);
    if (!candidates) {
      this.issues.error(`${field}.not_found`, `${refPath}/id`, retiredEntry(id) ?? `${field === 'template' ? 'O template' : 'O elemento'} "${id}" não existe no manifesto.`, {
        actual: id,
      });
      return null;
    }
    const entry = candidates.find((c) => c.version === version);
    if (!entry) {
      this.issues.error(`${field}.version_not_found`, `${refPath}/version`, `"${id}" não tem a versão ${version}.`, {
        expected: candidates.map((c) => c.version),
        actual: version,
      });
      return null;
    }
    // An unsupported size does not suppress anything else.
    const fits = (e: CatalogEntry) => e.constraints.sizes.some((s) => s.width === this.format.width && s.height === this.format.height);
    if (!fits(entry)) {
      const other = candidates.filter(fits).map((e) => `v${e.version}`).pop();
      const noun = field === 'template' ? 'outro template' : 'outro elemento';
      this.issues.error('constraint.size_unsupported', refPath, `"${id}" v${version} ainda não tem arranjo para ${frameSize(this.format)}.`, {
        expected: entry.constraints.sizes,
        actual: { width: this.format.width, height: this.format.height },
        hint: `Use ${other ? `"${id}" ${other}` : `${noun} que declare ${frameSize(this.format)} em constraints.sizes no manifesto`}, ou faça a peça em ${entry.constraints.sizes.map(frameSize).join(' ou ')}.`,
      });
    }
    return entry;
  }

  private propContext(entryId: string, siblingLayerIds: ReadonlySet<string> | null, layerRefs: LayerRefUse[] | undefined, tracks: TrackUse[]): PropContext {
    return {
      entryId,
      documentVersion: this.version,
      brandColors: this.brandColors,
      brandSurfaces: this.brandSurfaces,
      assets: this.assets,
      dataIds: this.dataIds,
      siblingLayerIds,
      layerRefs,
      tracks,
      colorMode: 'document',
      usedDataIds: this.usedDataIds,
    };
  }

  /**
   * Props of a template or element: the manifest schema, then the rules the schema cannot express. `durationFrames` is
   * the one of the layer or template scene and `startFrame` its absolute start; null when not known.
   */
  private checkEntryProps(entry: CatalogEntry, propsNode: JsonNode | undefined, path: string, durationFrames: number | null, startFrame: number | null, siblingLayerIds: ReadonlySet<string> | null = new Set(), layerRefs?: LayerRefUse[]): void {
    if (propsNode === undefined) return;
    const tracks: TrackUse[] = [];
    validateProps(propsNode, entry.props, `${path}/props`, this.propContext(entry.id, siblingLayerIds, layerRefs, tracks), this.issues);
    // Without narration a point by word is an error. With one in error, or an unknown start, nobody can tell.
    const wordFrame = this.narration.status === 'absent' ? undefined
      : this.narration.status === 'error' || startFrame === null ? null
      : wordFrameFrom(this.narration.words, startFrame);
    for (const use of tracks) {
      const track = checkTrack(use, { durationFrames, wordFrame, link: {} }, this.issues);
      if (track) this.tracks.push({ path: use.path, track, owner: path, prop: propOf(use), start: startFrame ?? 0, end: (startFrame ?? 0) + (durationFrames ?? 0) });
    }
    if (propsNode.kind !== 'object') return;
    checkRoute(entry.id, toPlain(propsNode) as Record<string, unknown>, `${path}/props`, this.issues);
    checkShots(entry, toPlain(propsNode) as Record<string, unknown>, `${path}/props`, this.sceneName, this.issues);
    for (const hit of invalidTex(entry, toPlain(propsNode) as Record<string, unknown>)) {
      this.issues.error(TEX_INVALID, `${path}/props${hit.pointer}`, `TeX recusado na posição ${hit.error.at + 1}: ${hit.error.message}.`, {
        actual: hit.tex,
        hint: 'A lista fechada de comandos está em docs/index.html#animacao-validacao.',
      });
    }
  }

  /** The links written since `first`, once every layer of the scene was read. */
  private checkLinks(first: number, layers: readonly HostingLayer[], ids: readonly (string | null)[]): void {
    // A layer without a readable id: nobody can tell what is missing.
    if (ids.includes(null)) return;
    const uses = this.tracks.slice(first).flatMap(({ path, owner, track }) => (track.kind === 'link' && track.source ? [{ path, owner, source: track.source }] : []));
    const tracksOf = ({ element, version }: HostingLayer) => Object.entries(this.elements.get(element)?.find((entry) => entry.version === version)?.props ?? {}).flatMap(([name, schema]) => (schema.type === 'track' ? [name] : []));
    for (const { code, path, message } of wrongLinks(uses, layers, new Set(ids as string[]), tracksOf)) this.issues.error(code, path, message);
  }

  private checkTemplateScene(
    entry: CatalogEntry,
    scene: JsonObjectNode,
    path: string,
    duration: number | null,
    written: SceneTiming | undefined,
    sceneStart: number | null,
  ): SceneBody | undefined {
    const propsNode = scene.map.get('props');
    const first = this.tracks.length;
    this.checkEntryProps(entry, propsNode, path, duration, sceneStart);
    this.checkLinks(first, [], []);
    if (duration !== null && written) {
      const isWords = 'wordStart' in written;
      this.checkDurationRule(entry, duration, {
        isWords,
        rulePath: isWords ? `${path}/timing` : `${path}/timing/durationFrames`,
        wordsPath: `${path}/timing`,
        propsNode,
      });
    }
    if (propsNode?.kind !== 'object') return undefined;
    const props = resolveProps(toPlain(propsNode) as Record<string, unknown>, entry.props);
    // Same condition as the duration rule above (the C# twin checks right after it).
    if (duration !== null && written) {
      for (const hit of framesBeyondScene(entry, props, duration)) {
        this.issues.error(FRAME_BEYOND_SCENE, `${path}/props${hit.pointer}`, `O quadro ${hit.value} fica depois do fim da cena (${duration} quadros, de 0 a ${duration - 1}): isso nunca apareceria.`, {
          expected: { max: duration - 1 },
          actual: hit.value,
          hint: 'O quadro é contado do início da cena (com o padrão do manifesto quando a prop não foi escrita). Diminua o valor ou alongue a cena.',
        });
      }
    }
    return {
      kind: 'template',
      template: { id: entry.id, version: entry.version },
      props,
    };
  }

  /** The layers of a scene, alone or over its template. */
  private checkLayers(
    scene: JsonObjectNode,
    path: string,
    sceneDuration: number | null,
    layerIds: Set<string>,
    sceneStart: number | null,
  ): ResolvedLayer[] | undefined {
    const layersPath = `${path}/layers`;
    const list = this.read.array(scene.map.get('layers'), layersPath);
    if (!list) return undefined;
    this.read.arrayLength(list, layersPath, 1, MAX_LAYERS);
    const layers: ResolvedLayer[] = [];
    const hosting: HostingLayer[] = [];
    const firstTrack = this.tracks.length;
    const sceneIds = list.items.map((item) => {
      const id = item.kind === 'object' ? item.map.get('id') : undefined;
      return id?.kind === 'string' ? id.value.toLowerCase() : null;
    });
    list.items.forEach((item, j) => {
      const layerPath = `${layersPath}/${j}`;
      const layer = this.read.object(item, layerPath);
      if (!layer) return;
      this.read.closed(layer, layerPath, LAYER_KEYS);
      const id = this.read.string(layer, 'id', layerPath, { required: true, format: isUuid, formatName: 'UUID não nulo' });
      if (id !== undefined) {
        if (layerIds.has(id.toLowerCase())) this.issues.error('schema.duplicate', `${layerPath}/id`, `O id de camada ${id} se repete.`, { actual: id });
        layerIds.add(id.toLowerCase());
      }
      const entry = layer.map.has('element')
        ? this.lookupEntry(layer, 'element', layerPath, this.elements)
        : (this.read.required(layer, 'element', layerPath), null);
      const startFrame = this.read.integer(layer, 'startFrame', layerPath, { required: true, min: 0, max: INT32_MAX });
      const endFrame = this.read.integer(layer, 'endFrame', layerPath, { required: true, min: 0, max: INT32_MAX });
      const z = this.read.integer(layer, 'z', layerPath, { required: true, min: -100, max: 100 });
      const propsNode = this.read.required(layer, 'props', layerPath);

      let frames: number | null = null;
      if (startFrame !== undefined && endFrame !== undefined) {
        if (endFrame <= startFrame) {
          this.issues.error('layer.frames_inverted', `${layerPath}/endFrame`, `endFrame (${endFrame}) precisa ser maior que startFrame (${startFrame}).`);
        } else {
          frames = endFrame - startFrame;
          // Without the scene duration this check is skipped (timing error upstream).
          if (sceneDuration !== null && endFrame > sceneDuration) {
            this.issues.error('layer.outside_scene', `${layerPath}/endFrame`, `endFrame (${endFrame}) passa do fim da cena (${sceneDuration}).`, {
              expected: { max: sceneDuration },
              actual: endFrame,
            });
          }
        }
      }
      if (!entry) return;
      const siblings = sceneIds.includes(null) ? null : new Set(sceneIds.filter((other): other is string => other !== sceneIds[j]));
      const refs: LayerRefUse[] = [];
      const layerStart = sceneStart === null || startFrame === undefined ? null : sceneStart + startFrame;
      this.checkEntryProps(entry, propsNode, layerPath, frames, layerStart, siblings, refs);
      if (id !== undefined && frames !== null) hosting.push({ id: id.toLowerCase(), element: entry.id, version: entry.version, startFrame: startFrame!, endFrame: endFrame!, refs, path: layerPath, props: propsNode?.kind === 'object' ? (toPlain(propsNode) as Record<string, unknown>) : undefined });
      if (frames !== null) {
        this.checkDurationRule(entry, frames, {
          isWords: false,
          rulePath: `${layerPath}/endFrame`,
          wordsPath: layerPath,
          propsNode,
          isLayer: true,
        });
      }
      if (id !== undefined && startFrame !== undefined && endFrame !== undefined && z !== undefined && propsNode?.kind === 'object') {
        layers.push({
          id,
          element: { id: entry.id, version: entry.version } satisfies EntryRef,
          startFrame,
          endFrame,
          z,
          props: resolveProps(toPlain(propsNode) as Record<string, unknown>, entry.props),
        });
      }
    });
    for (const ref of hostingCycles(hosting)) {
      this.issues.error('props.layer_ref.cycle', ref.path, 'As camadas se hospedam em círculo enquanto estão na tela juntas: nenhuma apareceria no quadro.', {
        actual: ref.target,
        hint: 'Uma camada desenhada dentro de outra não pode hospedar quem a desenha. Aponte outra camada, ou separe os trechos no tempo.',
      });
    }
    for (const ref of hostedGrounds(hosting)) {
      this.issues.error('props.layer_ref.ground', ref.path, 'Uma camada de fundo não pode ser movida: dentro de outra ela deixa de dizer a cor das letras da cena.', {
        actual: ref.target,
        hint: 'Aponte a camada que se move e deixe o fundo como camada comum, parado.',
      });
    }
    for (const { ref, kind, child, host } of wrongMembers(hosting)) {
      if (kind === 'owner') {
        this.issues.error('props.layer_ref.owner', ref.path, 'Uma camada só pode estar em um lugar, e esta já está em outro elemento da cena, ou repetida neste.', {
          actual: ref.target,
          hint: 'Tire a camada de um dos dois. Para mover tudo, ponha um motion.move dentro do outro.',
        });
      } else {
        this.issues.error('props.layer_ref.interval', ref.path, `A camada vai do quadro ${child.startFrame} ao ${child.endFrame}, e o elemento que a leva, do ${host.startFrame} ao ${host.endFrame}: fora dele ela saltaria para o lugar dela.`, {
          expected: { min: host.startFrame, max: host.endFrame },
          actual: { startFrame: child.startFrame, endFrame: child.endFrame },
          hint: 'Aumente o tempo de quem leva, ou diminua o da camada.',
        });
      }
    }
    for (const { code, path: at, message } of wrongPatterns(hosting)) this.issues.error(code, at, message);
    for (const { path: at, lacks } of wrongSquashes(hosting)) {
      this.issues.error('props.squash.unsupported', at, `Para amassar no quique é preciso que ${lacks.join('; que ')}.`, {
        hint: 'Amassar é só para ícone que cai. Tire squash, ou acerte o que falta.',
      });
    }
    this.checkLinks(firstTrack, hosting, sceneIds);
    return layers;
  }

  private checkDurationRule(
    entry: CatalogEntry,
    duration: number,
    where: { isWords: boolean; rulePath: string; wordsPath: string; propsNode: JsonNode | undefined; isLayer?: boolean },
  ): void {
    const rule: DurationRule = entry.durationRule;
    const violation = (path: string, message: string, expected: unknown) =>
      this.issues.error('duration_rule.violation', path, message, { expected, actual: duration });
    switch (rule.kind) {
      case 'fixed':
        if (where.isWords) violation(where.wordsPath, `"${entry.id}" tem duração fixa de ${rule.frames} quadros; timing por palavras não é aceito.`, { frames: rule.frames });
        else if (duration !== rule.frames) violation(where.rulePath, `"${entry.id}" exige exatamente ${rule.frames} quadros.`, { frames: rule.frames });
        return;
      case 'range':
        if (duration < rule.minFrames || duration > rule.maxFrames) {
          violation(where.rulePath, `"${entry.id}" aceita de ${rule.minFrames} a ${rule.maxFrames} quadros.`, {
            minFrames: rule.minFrames,
            maxFrames: rule.maxFrames,
          });
        }
        return;
      case 'perItem': {
        const items = this.itemCount(entry, rule.itemsProp, where.propsNode);
        if (items === null) return; // the list itself is invalid; its error explains it
        const min = items * rule.minFramesPerItem;
        const max = items * rule.maxFramesPerItem;
        if (duration < min || duration > max) {
          violation(where.rulePath, `${items} itens × ${rule.minFramesPerItem}…${rule.maxFramesPerItem} quadros aceitam de ${min} a ${max} quadros.`, {
            minFrames: min,
            maxFrames: max,
          });
        }
        return;
      }
      case 'fromWords':
        if (where.isLayer) {
          if (this.narration.status === 'absent') violation(where.wordsPath, `"${entry.id}" depende das palavras da narração; o documento não tem audio.narration.`, { kind: 'fromWords' });
        } else if (!where.isWords) {
          violation(where.wordsPath, `"${entry.id}" exige timing por palavras (wordStart/wordEnd).`, { kind: 'fromWords' });
        }
        return;
    }
  }

  private itemCount(entry: CatalogEntry, itemsProp: string, propsNode: JsonNode | undefined): number | null {
    // Without a props object the rule cannot be evaluated (its own error explains it).
    if (propsNode?.kind !== 'object') return null;
    const value = propsNode.map.get(itemsProp);
    if (value !== undefined) return value.kind === 'array' ? value.items.length : null;
    const fallback = entry.props[itemsProp]?.default;
    return Array.isArray(fallback) ? fallback.length : null;
  }

  private checkTotals(total: number, scenes: SceneOutcome[]): void {
    const { maxFrames, fps } = this.format;
    if (total > maxFrames) {
      this.issues.error('document.duration_exceeded', '/scenes', `O total de ${total} quadros passa de ${maxFrames} (${maxFrames / fps} s), o limite de ${frameSize(this.format)}.`, {
        expected: { max: maxFrames },
        actual: total,
      });
    }
    if (this.narration.status === 'ok') {
      const lastEnd = this.narration.words.reduce((max, w) => Math.max(max, w.endFrame), 0);
      if (lastEnd > total) {
        this.issues.error('audio.narration.words_after_end', '/audio/narration', `A última palavra termina no quadro ${lastEnd}, depois do fim do documento (${total}).`, {
          expected: lastEnd,
          actual: total,
        });
      }
      this.checkNarrationFits(scenes);
    }
  }

  /**
   * scene.narration.does_not_fit: an interior cut (the end of every scene but
   * the last; the document end is audio.narration.words_after_end) must not
   * land inside a word with more than NARRATION_CUT_TOLERANCE_FRAMES of it on
   * each side. Only runs when every scene has a duration (called from
   * checkTotals). One error per scene, for the lowest word index; the path is
   * the timing that decides the scene end.
   */
  private checkNarrationFits(scenes: SceneOutcome[]): void {
    if (this.narration.status !== 'ok') return;
    const words = this.narration.words;
    let cut = 0;
    scenes.forEach((outcome, i) => {
      cut += outcome.duration as number;
      if (i === scenes.length - 1) return;
      const word = words.find((w) => w.startFrame < cut && cut < w.endFrame && Math.min(cut - w.startFrame, w.endFrame - cut) > NARRATION_CUT_TOLERANCE_FRAMES);
      if (!word) return;
      const byWords = outcome.timing !== undefined && 'wordStart' in outcome.timing;
      this.issues.error(
        'scene.narration.does_not_fit',
        byWords ? `/scenes/${i}/timing` : `/scenes/${i}/timing/durationFrames`,
        `A cena termina no quadro ${cut}, no meio da palavra ${word.index} ("${word.text}", quadros ${word.startFrame}–${word.endFrame}).`,
        {
          expected: { word: word.index, startFrame: word.startFrame, endFrame: word.endFrame, toleranceFrames: NARRATION_CUT_TOLERANCE_FRAMES },
          actual: cut,
          hint: byWords
            ? `Inclua a palavra ${word.index} no intervalo (wordEnd) ou termine a cena antes dela.`
            : `Termine a cena até o quadro ${word.startFrame + NARRATION_CUT_TOLERANCE_FRAMES} ou a partir do ${word.endFrame - NARRATION_CUT_TOLERANCE_FRAMES} (ajuste durationFrames), ou use timing por palavras.`,
        },
      );
    });
  }

  /** Warnings are only computed when there is no error. */
  private computeWarnings(total: number, dataNodes: (JsonObjectNode | undefined)[], scenes: SceneOutcome[]): void {
    for (const { path, track } of this.tracks) {
      for (const warning of trackWarnings(track)) this.issues.warning(warning.code, path + warning.path, warning.message);
    }
    const wobbles = this.tracks.flatMap(({ track, ...place }) => (track.wobble ? [{ ...place, wobble: track.wobble }] : []));
    for (const twin of sameWobbles(wobbles)) this.issues.warning(twin.code, twin.path, twin.message);
    dataNodes.forEach((node, i) => {
      const id = node?.map.get('id');
      if (id?.kind === 'string' && !this.usedDataIds.has(id.value)) {
        this.issues.warning('data.unused', `/data/${i}`, `A série "${id.value}" não é referenciada por nenhum dataRef.`);
      }
    });
    if (this.format.name === 'vertical' && total > REELS_WARNING_FRAMES) {
      this.issues.warning('document.duration_over_reels', '/scenes', `${total} quadros passam de 90 s, o limite do Reels do Facebook.`, {
        expected: { max: REELS_WARNING_FRAMES },
        actual: total,
      });
    }
    if (this.narration.status === 'ok') {
      // Words fit (checked as an error); only the silent tail passes the end.
      if (this.narration.audioMicros * DOCUMENT_FPS > total * 1_000_000) {
        this.issues.warning('audio.narration.trailing_cut', '/audio/narration', 'O áudio da narração passa do fim do documento; a cauda silenciosa será cortada.', {
          actual: microsecondsToFrameCeil(this.narration.audioMicros),
          expected: total,
        });
      }
    }
    if (this.music && this.musicTrack && this.musicTrack.durationSeconds !== null) {
      // Integer microseconds, as in C#, so both agree on the boundary.
      const available = secondsToMicroseconds(this.musicTrack.durationSeconds) - secondsToMicroseconds(this.music.startSeconds);
      if (available * DOCUMENT_FPS < total * 1_000_000) {
        this.issues.warning('audio.music.ends_early', '/audio/music', 'A faixa acaba antes do fim do documento; o fim fica sem música (ela não é repetida).', {
          expected: { minSeconds: total / DOCUMENT_FPS },
          actual: available / 1_000_000,
        });
      }
    }
    if (this.sonify && !scenes.some((outcome) => outcome.template && isSonifiedTemplate(outcome.template))) {
      this.issues.warning('audio.sonify.no_data_scenes', '/audio/sonify', 'O Sonify está ligado, mas nenhuma cena usa um template DataSound; a trilha sairá em silêncio.', {
        expected: SONIFIED_TEMPLATES.map((t) => `${t.id}@${t.version}`),
      });
    }
    // Text of the previous scene (all its props, or all its layers) is already on screen at the cut: identical
    // values do not count again (countNewWords). Same order and rule as the C# validator.
    let previousTexts = new Set<string>();
    scenes.forEach((outcome, i) => {
      const scene = outcome.body;
      const sceneTexts = new Set<string>();
      if (scene && outcome.duration !== null) {
        if (scene.kind === 'template') {
          const entry = this.findEntry(this.templates, scene.template);
          if (entry) {
            const texts = visibleTexts(scene.props, entry.props);
            texts.forEach((text) => sceneTexts.add(text));
            this.readingSpeed(countNewWords(texts, previousTexts), outcome.duration, `/scenes/${i}/props`);
          }
        }
        scene.layers?.forEach((layer, j) => {
          const entry = this.findEntry(this.elements, layer.element);
          if (!entry) return;
          const texts = visibleTexts(layer.props, entry.props);
          texts.forEach((text) => sceneTexts.add(text));
          this.readingSpeed(countNewWords(texts, previousTexts), layer.endFrame - layer.startFrame, `/scenes/${i}/layers/${j}/props`);
        });
      }
      previousTexts = sceneTexts;
    });
  }

  private readingSpeed(words: number, frames: number, path: string): void {
    // words / (frames / fps) > 10, in integers.
    if (words * DOCUMENT_FPS > MAX_WORDS_PER_SECOND * frames) {
      this.issues.warning('text.reading_speed', path, `${words} palavras em ${frames} quadros passam de ${MAX_WORDS_PER_SECOND} palavras por segundo.`, {
        expected: { maxWordsPerSecond: MAX_WORDS_PER_SECOND },
        actual: Math.round(((words * DOCUMENT_FPS) / frames) * 100) / 100,
      });
    }
  }

  private findEntry(registry: Map<string, CatalogEntry[]>, ref: EntryRef): CatalogEntry | undefined {
    return registry.get(ref.id)?.find((e) => e.version === ref.version);
  }

  private buildComposition(total: number, brand: string, destination: Destination | undefined, data: ResolvedDataSeries[], outcomes: SceneOutcome[]): ResolvedComposition {
    let cursor = 0;
    const scenes: ResolvedScene[] = outcomes.map((outcome) => {
      const duration = outcome.duration as number;
      const base = outcome.body as SceneBody;
      const startFrame = cursor;
      cursor += duration;
      // Key order mirrors the spec's composition example.
      const head = {
        id: outcome.id as string,
        name: outcome.name as string,
        startFrame,
        endFrame: cursor,
        durationFrames: duration,
        timing: outcome.timing as SceneTiming,
        transition: outcome.transition,
      };
      return base.kind === 'template'
        ? { ...head, kind: 'template' as const, template: base.template, props: base.props, ...(base.layers ? { layers: base.layers } : {}) }
        : { ...head, kind: 'layers' as const, layers: base.layers };
    });
    const narration = this.narration.status === 'ok' ? this.narration : null;
    return {
      contract: DOCUMENT_CONTRACT,
      version: this.version,
      revisionId: this.context.revisionId ?? null,
      documentSha256: this.context.documentSha256 ?? this.documentHash(),
      manifestSha256: this.context.manifestSha256 ?? null,
      width: this.format.width,
      height: this.format.height,
      fps: DOCUMENT_FPS,
      durationFrames: total,
      brand,
      ...(destination ? { destination } : {}),
      narration: narration ? narration.ref : null,
      words: narration ? narration.words : null,
      // v2 keys only in a v2 composition, in the C# canonical order; a v1
      // composition keeps its exact v1 shape.
      ...(this.version >= 2 ? { music: this.music, sonify: this.sonify } : {}),
      data,
      scenes,
    };
  }
}

function frameSize({ width, height }: { width: number; height: number }): string {
  return `${width} × ${height}`;
}

function groupEntries(entries: CatalogEntry[]): Map<string, CatalogEntry[]> {
  const map = new Map<string, CatalogEntry[]>();
  for (const entry of entries) {
    const list = map.get(entry.id) ?? [];
    list.push(entry);
    map.set(entry.id, list);
  }
  return map;
}

/** Key helper re-exported for consumers that index the manifest. */
export { entryKey };
