export function readAnnual<T>(
  stream: ReadableStream<Uint8Array> | null,
  onStage: (stage: string) => void,
): Promise<
  | { error: string }
  | { report: T; saved?: boolean; files: Record<string, string> }
>;
export function bytes(s: string): Uint8Array<ArrayBuffer>;
