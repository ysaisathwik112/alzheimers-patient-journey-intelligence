/** Dates are stored as YYYY-MM-DD and shown to people as DD-MM-YYYY. */
export const dmy = (text: string) => text.replace(/(\d{4})-(\d{2})-(\d{2})/g, "$3-$2-$1");
export const iso = (text: string) => text.trim().replace(/^(\d{2})-(\d{2})-(\d{4})$/, "$3-$2-$1");
export const dateField = { type: "text", inputMode: "numeric", placeholder: "DD-MM-YYYY", pattern: "\\d{2}-\\d{2}-\\d{4}", maxLength: 10, title: "DD-MM-YYYY" } as const;
