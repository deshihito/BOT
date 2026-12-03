// One Prompter のサーバー側 LLM クライアント（DeepAI Code）。
// Bot 側 core/general/ai/ai_deepai_code.py と同じ DeepAI Code 経由で、
// 共有クライアントは lib/deepai-code.ts にある（キー・レーン探査・
// free ティアの実行段ガードはそちらに集約）。
// API キーが未設定なら呼び出し側がルールベース版にフォールバックする。
// 「より考える」(think) は DeepAI Code では reasoning_effort を送らないため、
// 受け取るだけで生成には使わない。

import {
  buildFollowupMessages,
  buildFollowupRetryMessages,
  buildQuestionsMessages,
  buildQuestionsRetryMessages,
  buildRefineMessages,
  buildReviseMessages,
  buildSynthesizeMessages,
  buildVerifyMessages,
  cleanSynthesizedPrompt,
  parseFollowupQuestionsJson,
  parseQuestionsJson,
  parseVerificationJson,
  resolvePromptLang,
  resolveQuestionCount,
  resolveThink,
  type ChatMessage,
  type LlmAnswer,
  type LlmQuestion,
} from "./one-prompter-llm";
import { deepaiChat, DEEPAI_DEFAULT_MODEL } from "../deepai-code";

export const DEFAULT_MODEL = DEEPAI_DEFAULT_MODEL;
/**
 * 合成後の自己検証と直しの各呼び出しの上限時間。
 * 下書き生成（既定30秒）と合わせて route の maxDuration=60秒に収まるよう、
 * 追加の2呼び出しは短めに切る（通常応答は数秒で返る前提の上限値）。
 */
const VERIFY_TIMEOUT_MS = 15_000;

type Env = Record<string, string | undefined>;
type FetchImpl = typeof fetch;

export function onePrompterModel(env: Env = process.env): string {
  return env.ONE_PROMPTER_MODEL?.trim() || DEFAULT_MODEL;
}

/**
 * Chat Completions を1回実行して本文を返す（DeepAI Code 経由）。
 * think は互換のため受け取るが、DeepAI Code では reasoning_effort を
 * 送らない。apiKey が渡された場合はそのキーだけを使う。
 */
export async function deepaiChatForOnePrompter(
  messages: ChatMessage[],
  options: {
    maxTokens: number;
    env?: Env;
    fetchImpl?: FetchImpl;
    timeoutMs?: number;
    think?: unknown;
    apiKey?: string;
  },
): Promise<string> {
  const env = options.env ?? process.env;
  void resolveThink(options.think);
  return deepaiChat(messages, {
    maxTokens: options.maxTokens,
    env,
    fetchImpl: options.fetchImpl,
    timeoutMs: options.timeoutMs,
    apiKey: options.apiKey,
    model: onePrompterModel(env),
  });
}

/** 二択質問を LLM で生成する。形式が崩れたら1回だけ組み直し、それでも駄目なら null。 */
export async function generateQuestionsWithLlm(
  rough: string,
  deps: { env?: Env; fetchImpl?: FetchImpl; count?: unknown; think?: unknown; apiKey?: string } = {},
): Promise<LlmQuestion[] | null> {
  const count = resolveQuestionCount(deps.count);
  const chatDeps = { env: deps.env, fetchImpl: deps.fetchImpl, think: deps.think, apiKey: deps.apiKey };
  const first = await deepaiChatForOnePrompter(buildQuestionsMessages(rough, count), { maxTokens: 1400, ...chatDeps });
  const parsed = parseQuestionsJson(first, count);
  if (parsed) return parsed;
  const second = await deepaiChatForOnePrompter(buildQuestionsRetryMessages(rough, count), { maxTokens: 1400, ...chatDeps });
  return parseQuestionsJson(second, count);
}

/**
 * 深掘り（2ラウンド目）の二択質問を LLM で生成する。
 * 戻り値が空配列なら「残っている曖昧な箇所なし＝深掘りなし」の正常系。
 * 形式が崩れたら1回だけ組み直し、それでも読めなければ null（呼び出し側は合成へ進む）。
 */
export async function generateFollowupQuestionsWithLlm(
  rough: string,
  answers: LlmAnswer[],
  deps: { env?: Env; fetchImpl?: FetchImpl; think?: unknown; apiKey?: string } = {},
): Promise<LlmQuestion[] | null> {
  const asked = answers.map((a) => a.question);
  const first = await deepaiChatForOnePrompter(buildFollowupMessages(rough, answers), { maxTokens: 700, ...deps });
  const parsed = parseFollowupQuestionsJson(first, asked);
  if (parsed) return parsed;
  const second = await deepaiChatForOnePrompter(buildFollowupRetryMessages(rough, answers), { maxTokens: 700, ...deps });
  return parseFollowupQuestionsJson(second, asked);
}

/**
 * 完成プロンプトを LLM で合成する。整形できなければ null。
 * 合成は「下書き生成 → 自己検証 → 問題があれば1回だけ直し」の順に行い、
 * 検証して直してから出す。検証・直しの呼び出しが失敗したり応答の形式が
 * 崩れたりした場合は下書きをそのまま返す（この段の失敗では落とさない）。
 * 下書き生成自体の失敗（例外・整形不可）は従来どおり呼び出し側に委ねる。
 */
export async function synthesizeWithLlm(
  rough: string,
  answers: LlmAnswer[],
  deps: { env?: Env; fetchImpl?: FetchImpl; lang?: unknown; think?: unknown; apiKey?: string } = {},
): Promise<string | null> {
  // 出力言語モード（不正値は hybrid に丸める）。検証・直しも同じモードで通す。
  const lang = resolvePromptLang(deps.lang);
  const chatDeps = { env: deps.env, fetchImpl: deps.fetchImpl, think: deps.think, apiKey: deps.apiKey };
  const raw = await deepaiChatForOnePrompter(buildSynthesizeMessages(rough, answers, lang), { maxTokens: 1800, ...chatDeps });
  const draft = cleanSynthesizedPrompt(raw);
  if (!draft) return null;

  const verifyDeps = { env: deps.env, fetchImpl: deps.fetchImpl, timeoutMs: VERIFY_TIMEOUT_MS, think: deps.think, apiKey: deps.apiKey };
  let issues: string[] | null;
  try {
    const verifyRaw = await deepaiChatForOnePrompter(buildVerifyMessages(rough, answers, draft, lang), { maxTokens: 800, ...verifyDeps });
    issues = parseVerificationJson(verifyRaw);
  } catch {
    // 検証の呼び出しに失敗したら、下書きをそのまま出す
    return draft;
  }
  if (!issues || issues.length === 0) return draft;

  try {
    const refinedRaw = await deepaiChatForOnePrompter(buildRefineMessages(rough, answers, draft, issues, lang), {
      maxTokens: 2400,
      ...verifyDeps,
    });
    return cleanSynthesizedPrompt(refinedRaw) ?? draft;
  } catch {
    // 直しの呼び出しに失敗したら、下書きをそのまま出す
    return draft;
  }
}

/**
 * 完成プロンプトを修正指示どおりに LLM で書き直す。整形できなければ null。
 * lang 指定時はその出力言語モードで、未指定なら現在のプロンプトの言語に合わせて書き直す。
 */
export async function reviseWithLlm(
  prompt: string,
  instruction: string,
  deps: { env?: Env; fetchImpl?: FetchImpl; lang?: unknown; think?: unknown; apiKey?: string } = {},
): Promise<string | null> {
  const messages =
    deps.lang === undefined
      ? buildReviseMessages(prompt, instruction)
      : buildReviseMessages(prompt, instruction, resolvePromptLang(deps.lang));
  const raw = await deepaiChatForOnePrompter(messages, {
    maxTokens: 2400,
    env: deps.env,
    fetchImpl: deps.fetchImpl,
    think: deps.think,
    apiKey: deps.apiKey,
  });
  return cleanSynthesizedPrompt(raw);
}
