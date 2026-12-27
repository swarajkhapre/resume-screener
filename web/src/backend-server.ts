/** The normal setup: the API is on the server that sent this page. */

export const IN_BROWSER: boolean = false;
export const send = (path: string, init?: RequestInit): Promise<Response> => fetch(path, init);
export const hasSession = () => true; // only the server knows
export const useStatus = () => "";
