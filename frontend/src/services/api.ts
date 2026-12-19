const API_BASE_URL = import.meta.env.VITE_TAX_DOC_API_ENDPOINT || '/api/v1';
const ENABLE_API_LOGS = import.meta.env.DEV || import.meta.env.VITE_DEBUG_API === 'true';

const logger = {
  info(msg: string, meta?: unknown) {
    if (ENABLE_API_LOGS) console.info(`[API] ${msg}`, meta ?? '');
  },
  warn(msg: string, meta?: unknown) {
    if (ENABLE_API_LOGS) console.warn(`[API] ${msg}`, meta ?? '');
  },
  error(msg: string, meta?: unknown) {
    if (ENABLE_API_LOGS) console.error(`[API] ${msg}`, meta ?? '');
  },
};

export interface ApiErrorPayload {
  code?: string;
  message?: string;
  detail?:
    | string
    | {
        message?: string;
        code?: string;
      };
}

export class ApiClientError extends Error {
  status: number;
  code?: string;

  constructor(message: string, status: number, code?: string) {
    super(message);
    this.name = 'ApiClientError';
    this.code = code;
    this.status = status;
  }
}

export type ApiRequestOptions = RequestInit & {
  responseType?: 'json' | 'blob' | 'text';
};

function isPlainObject(value: unknown): value is Record<string, any> {
  return typeof value === 'object' && value !== null && !(value instanceof Blob);
}

function base64ToPdfBlob(base64: string): Blob {
  const cleaned = base64.includes(',') ? base64.split(',')[1] : base64;
  const binary = atob(cleaned);
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i++) {
    bytes[i] = binary.charCodeAt(i);
  }
  return new Blob([bytes], { type: 'application/pdf' });
}

async function resolveBlobFromPayload(raw: unknown): Promise<Blob> {
  if (raw instanceof Blob) {
    return raw.type === 'application/pdf'
      ? raw
      : new Blob([raw], { type: 'application/pdf' });
  }

  if (raw instanceof ArrayBuffer) {
    return new Blob([new Uint8Array(raw)], { type: 'application/pdf' });
  }

  if (ArrayBuffer.isView(raw)) {
    const copy = new Uint8Array(raw.byteLength);
    copy.set(new Uint8Array(raw.buffer, raw.byteOffset, raw.byteLength));
    return new Blob([copy], { type: 'application/pdf' });
  }

  if (isPlainObject(raw)) {
    if (raw.blob instanceof Blob) return raw.blob;
    if (raw.data instanceof Blob) return raw.data;
    if (typeof raw.base64 === 'string') return base64ToPdfBlob(raw.base64);
    if (typeof raw.content === 'string') return base64ToPdfBlob(raw.content);
    if (typeof raw.url === 'string') {
      const res = await fetch(raw.url);
      return res.blob();
    }
  }

  throw new ApiClientError(
    'Unexpected non-Response payload for blob request',
    500,
    'INVALID_BLOB_PAYLOAD'
  );
}

export async function apiRequest(
  relativePath: string,
  options: ApiRequestOptions = {}
) {
  const { responseType = 'json', ...fetchOptions } = options;
  const method = (fetchOptions.method || 'GET').toUpperCase();
  const normalizedPath = relativePath.startsWith('/')
    ? relativePath.slice(1)
    : relativePath;
  const url = `${API_BASE_URL}/${normalizedPath}`;
  const startTime = performance.now();

  const headers = new Headers(fetchOptions.headers || {});
  const isFormData =
    typeof FormData !== 'undefined' && fetchOptions.body instanceof FormData;
  if (
    responseType === 'json' &&
    !isFormData &&
    !headers.has('Content-Type')
  ) {
    headers.set('Content-Type', 'application/json');
  }

  logger.info(`${method} ${normalizedPath} -> sending`);
  let response: Response;
  try {
    response = await fetch(url, {
      ...fetchOptions,
      headers,
    });
  } catch (networkError) {
    const durationMs = Math.round(performance.now() - startTime);
    const errMessage =
      networkError instanceof Error
        ? networkError.message
        : 'Network error while reaching server';
    logger.error(
      `${method} ${normalizedPath} -> network error (${durationMs}ms)`,
      networkError
    );
    throw new ApiClientError(errMessage, 0, 'NETWORK ERROR');
  }

  const durationMs = Math.round(performance.now() - startTime);

  // Guard in case a fetch wrapper/interceptor already returned a non-Response object
  if (!(response instanceof Response)) {
    logger.warn(
      `${method} ${normalizedPath} -> non-Response object returned (${durationMs}ms)`,
      response
    );
    if (responseType === 'blob') {
      return resolveBlobFromPayload(response);
    }
    return response;
  }

  if (!response.ok) {
    const errorText = await response.text().catch(() => '');
    let payload: ApiErrorPayload | null = null;
    if (errorText) {
      try {
        payload = JSON.parse(errorText);
      } catch {
        payload = null;
      }
    }

    const code =
      payload?.code ??
      (typeof payload?.detail === 'object' ? payload.detail?.code : undefined);
    const message =
      payload?.message ??
      (typeof payload?.detail === 'object'
        ? payload.detail?.message
        : undefined) ??
      (typeof payload?.detail === 'string' ? payload.detail : null) ??
      (errorText && !payload ? errorText : null) ??
      `Request failed (${response.status})`;

    logger.warn(
      `${method} ${normalizedPath} -> ${response.status} (${durationMs}ms)`,
      {
        code,
        message,
      }
    );
    throw new ApiClientError(message, response.status, code);
  }

  logger.info(
    `${method} ${normalizedPath} -> ${response.status} (${durationMs}ms)`
  );

  if (responseType === 'blob') {
    return response.blob();
  }
  if (responseType === 'text') {
    return response.text();
  }

  return response.json().catch(() => null);
}