// DeepAI Code のサーバー側クライアント（web 共通）。
// Bot 側 core/general/ai/ai_deepai_code.py と同じ流儀:
// - 上流は https://api.deepai.org/deepai_code（OpenAI 互換 chat/completions）
// - 認証は Authorization ではなく Api-Key ヘッダ
// - 毎日の無料枠 (Theos) の付与にはマシン指紋ヘッダが必要
//   （生のマシンIDは送らず、sha256 化した hex だけを送る）
// - 課金レーン版数 X-DeepAI-Code-Theos は候補を探査してキャッシュする
// - AGO に載せるのは free ティア（theosPerRequest が 0）のモデルだけ。
//   目録で確認できないモデルは上流へ送らない（フェイルクローズ）
// API キーが未設定なら呼び出し側がルールベース版にフォールバックする。

import { createHash, randomBytes } from "node:crypto";
import { readFileSync } from "node:fs";

export const DEEPAI_DEFAULT_MODEL = "muse-ember";
const DEFAULT_BASE_URL = "https://api.deepai.org";
const REQUEST_TIMEOUT_MS = 30_000;
// 課金レーン版数の探査順（Bot 側 LANE_CANDIDATES と同じ）。
const LANE_CANDIDATES = ["4", "5", "6", "8", "12", "3", "2"];
const USER_AGENT = "AGO-BOT/deepai-code-route";
const SYSTEM_FALLBACK = "あなたはDiscord上の親切なアシスタントです。日本語で簡潔かつ正確に回答してください。";

type Env = Record<string, string | undefined>;
type FetchImpl = typeof fetch;

export type ChatMessage = {
  role: string;
  content: unknown;
};

export type DeepaiModel = {
  id: string;
  name: string;
  supportsImages: boolean;
};

const INSTANCE_ID = randomBytes(16).toString("hex");
let laneCache: string | null = null;
let modelsCache: DeepaiModel[] = [];

/** 利用可能な API キーを優先順に返す（実質1本。配列形は呼び出し側の都合）。 */
export function deepaiApiKeys(env: Env = process.env): string[] {
  const key = env.DEEPAI_CODE_API_KEY?.trim() || env.DEEPAI_API_KEY?.trim() || "";
  return key ? [key] : [];
}

export function deepaiBaseUrl(env: Env): string {
  return (env.DEEPAI_CODE_BASE_URL?.trim() || DEFAULT_BASE_URL).replace(/\/+$/, "");
}

export class DeepAIHttpError extends Error {
  status: number;
  constructor(status: number) {
    super(`DeepAI Code API error ${status}`);
    this.status = status;
  }
}

function machineFingerprint(): string {
  for (const path of ["/sys/class/dmi/id/product_uuid", "/etc/machine-id"]) {
    try {
      const raw = readFileSync(path, "utf8").replace(/\s+/g, "").toLowerCase();
      if (raw) return createHash("sha256").update(raw).digest("hex");
    } catch {
      // 読めない環境では指紋なしで送る。
    }
  }
  return "";
}

function buildHeaders(apiKey: string, lane: string | null): Record<string, string> {
  const headers: Record<string, string> = {
    "Api-Key": apiKey,
    "User-Agent": USER_AGENT,
    "X-DeepAI-Code-Instance": INSTANCE_ID,
    "Content-Type": "application/json",
  };
  const fingerprint = machineFingerprint();
  if (fingerprint) headers["X-DeepAI-Code-Machine"] = fingerprint;
  if (lane) headers["X-DeepAI-Code-Theos"] = lane;
  return headers;
}

function isFree(theosPerRequest: unknown): boolean {
  const value = Number(String(theosPerRequest ?? "").trim());
  return Number.isFinite(value) && String(theosPerRequest ?? "").trim() !== "" && value === 0;
}

function parseModels(payload: unknown): DeepaiModel[] {
  const raw = Array.isArray(payload)
    ? payload
    : ((payload as { data?: unknown; models?: unknown })?.data ??
      (payload as { models?: unknown })?.models);
  if (!Array.isArray(raw)) return [];
  const models: DeepaiModel[] = [];
  for (const item of raw) {
    if (!item || typeof item !== "object") continue;
    const record = item as Record<string, unknown>;
    const id = typeof record.id === "string" ? record.id.trim() : "";
    if (!id) continue;
    if (String(record.api ?? "").trim().toLowerCase() === "openai-responses") continue;
    if (!isFree(record.theosPerRequest)) continue;
    const inputs = Array.isArray(record.input) ? record.input : [];
    models.push({
      id,
      name: typeof record.name === "string" && record.name ? record.name : id,
      supportsImages: inputs.some((value) =>
        ["image", "images", "vision"].includes(String(value).toLowerCase()),
      ),
    });
  }
  return models.sort((a, b) => a.id.localeCompare(b.id));
}

async function requestJson(
  fetchImpl: FetchImpl,
  env: Env,
  apiKey: string,
  method: string,
  path: string,
  lane: string | null,
  body?: unknown,
  timeoutMs?: number,
): Promise<{ status: number; data: unknown }> {
  const response = await fetchImpl(`${deepaiBaseUrl(env)}${path}`, {
    method,
    headers: buildHeaders(apiKey, lane),
    body: body === undefined ? undefined : JSON.stringify(body),
    cache: "no-store",
    signal: AbortSignal.timeout(timeoutMs ?? REQUEST_TIMEOUT_MS),
  });
  let data: unknown = null;
  try {
    data = await response.json();
  } catch {
    data = null;
  }
  return { status: response.status, data };
}

async function resolveLane(
  fetchImpl: FetchImpl,
  env: Env,
  apiKey: string,
  timeoutMs?: number,
): Promise<{ lane: string; models: DeepaiModel[] }> {
  if (laneCache) {
    const { status, data } = await requestJson(
      fetchImpl, env, apiKey, "GET", "/deepai_code/models", laneCache, undefined, timeoutMs,
    );
    if (status !== 426) {
      if (status >= 400) throw new DeepAIHttpError(status);
      const models = parseModels(data);
      modelsCache = models;
      return { lane: laneCache, models };
    }
    laneCache = null;
  }
  for (const candidate of LANE_CANDIDATES) {
    const { status, data } = await requestJson(
      fetchImpl, env, apiKey, "GET", "/deepai_code/models", candidate, undefined, timeoutMs,
    );
    if (status === 426) continue;
    if (status >= 400) throw new DeepAIHttpError(status);
    laneCache = candidate;
    const models = parseModels(data);
    modelsCache = models;
    return { lane: candidate, models };
  }
  throw new Error("DeepAI Codeの課金レーン版数を特定できませんでした。");
}

/** free ティアのモデル目録を取得する。キー未設定・失敗時は空。 */
export async function fetchFreeModels(options: {
  env?: Env;
  fetchImpl?: FetchImpl;
  apiKey?: string;
  timeoutMs?: number;
} = {}): Promise<DeepaiModel[]> {
  const env = options.env ?? process.env;
  const fetchImpl = options.fetchImpl ?? fetch;
  const apiKey = options.apiKey?.trim() || deepaiApiKeys(env)[0] || "";
  if (!apiKey) return [];
  try {
    const { models } = await resolveLane(fetchImpl, env, apiKey, options.timeoutMs);
    return models;
  } catch {
    return [];
  }
}

function ensureSystemMessage(messages: ChatMessage[]): ChatMessage[] {
  if (messages.length > 0 && ["system", "developer"].includes(String(messages[0].role).toLowerCase())) {
    return messages;
  }
  return [{ role: "system", content: SYSTEM_FALLBACK }, ...messages];
}

export type ChatCompletionOptions = {
  maxTokens: number;
  env?: Env;
  fetchImpl?: FetchImpl;
  timeoutMs?: number;
  /** ログインユーザーが登録した自前キー。渡された場合はこのキーだけを使う。 */
  apiKey?: string;
  model?: string;
  tools?: unknown[];
  toolChoice?: unknown;
};

/**
 * Chat Completions を1回実行して JSON 全体を返す。
 * free ティアでないモデルは目録で確認してから弾く（フェイルクローズ）。
 */
export async function deepaiChatCompletion(
  messages: ChatMessage[],
  options: ChatCompletionOptions,
): Promise<Record<string, unknown>> {
  const env = options.env ?? process.env;
  const fetchImpl = options.fetchImpl ?? fetch;
  const apiKey = options.apiKey?.trim() || deepaiApiKeys(env)[0] || "";
  if (!apiKey) throw new Error("DEEPAI_API_KEY が設定されていません。");
  const model = options.model?.trim() || env.DEEPAI_DEFAULT_MODEL?.trim() || DEEPAI_DEFAULT_MODEL;
  const { lane, models } = await resolveLane(fetchImpl, env, apiKey, options.timeoutMs);
  const catalog = models.length > 0 ? models : modelsCache;
  if (catalog.length === 0) {
    throw new Error("DeepAI Codeのモデル一覧を確認できないため、実行できませんでした。");
  }
  if (!catalog.some((item) => item.id === model)) {
    throw new Error(`モデル ${model} は AGO では使えません（free ティアのみ利用可）。`);
  }
  const payload: Record<string, unknown> = {
    model,
    messages: ensureSystemMessage(messages),
    max_tokens: options.maxTokens,
    stream: false,
  };
  if (options.tools) {
    payload.tools = options.tools;
    payload.tool_choice = options.toolChoice ?? "auto";
  }
  const { status, data } = await requestJson(
    fetchImpl, env, apiKey, "POST", "/deepai_code/chat/completions", lane, payload, options.timeoutMs,
  );
  if (status === 426) {
    laneCache = null;
    const retry = await resolveLane(fetchImpl, env, apiKey, options.timeoutMs);
    const second = await requestJson(
      fetchImpl, env, apiKey, "POST", "/deepai_code/chat/completions", retry.lane, payload, options.timeoutMs,
    );
    if (second.status >= 400) throw new DeepAIHttpError(second.status);
    if (!second.data || typeof second.data !== "object") throw new Error("DeepAI Codeの応答形式が不正です。");
    return second.data as Record<string, unknown>;
  }
  if (status >= 400) throw new DeepAIHttpError(status);
  if (!data || typeof data !== "object") throw new Error("DeepAI Codeの応答形式が不正です。");
  return data as Record<string, unknown>;
}

export function extractContent(data: unknown): string {
  const choices = (data as { choices?: unknown })?.choices;
  if (!Array.isArray(choices) || choices.length === 0) return "";
  const content = (choices[0] as { message?: { content?: unknown } })?.message?.content;
  if (typeof content === "string") return content.trim();
  if (Array.isArray(content)) {
    return content
      .map((part) =>
        part && typeof part === "object" && typeof (part as { text?: unknown }).text === "string"
          ? (part as { text: string }).text
          : "",
      )
      .join("\n")
      .trim();
  }
  return "";
}

/** Chat Completions を1回実行して本文を返す。空応答はエラーにする。 */
export async function deepaiChat(
  messages: ChatMessage[],
  options: ChatCompletionOptions,
): Promise<string> {
  const data = await deepaiChatCompletion(messages, options);
  const content = extractContent(data);
  if (!content) throw new Error("DeepAI Code の応答に回答本文がありませんでした。");
  return content;
}

/**
 * 画像入力のチャット。目録で画像対応が確認できる free モデルを順に試し、
 * 最初に得られた本文を返す。キー未設定・全モデル失敗時は null。
 * modelOverride があればそれを先頭候補にする。
 */
export async function deepaiImageChat(
  imageDataUrl: string,
  prompt: string,
  options: {
    maxTokens: number;
    env?: Env;
    fetchImpl?: FetchImpl;
    timeoutMs?: number;
    modelOverride?: string;
  },
): Promise<string | null> {
  const env = options.env ?? process.env;
  const fetchImpl = options.fetchImpl ?? fetch;
  if (deepaiApiKeys(env).length === 0) return null;
  const models = await fetchFreeModels({ env, fetchImpl, timeoutMs: options.timeoutMs });
  const visionIds = models.filter((model) => model.supportsImages).map((model) => model.id);
  const candidates = [...new Set([...(options.modelOverride ? [options.modelOverride] : []), ...visionIds])];
  for (const model of candidates) {
    try {
      const content = await deepaiChat(
        [{
          role: "user",
          content: [
            { type: "text", text: prompt },
            { type: "image_url", image_url: { url: imageDataUrl } },
          ],
        }],
        { maxTokens: options.maxTokens, env, fetchImpl, timeoutMs: options.timeoutMs, model },
      );
      if (content) return content;
    } catch (error) {
      console.warn(`deepai-code: image chat failed (model=${model}): ${error instanceof Error ? error.message : "unknown"}`);
    }
  }
  return null;
}
