/** The deployment's public settings, from infra/.env (see next.config.js). */
export const projectName = process.env.NEXT_PUBLIC_PROJECT_NAME || "Runbase";

/** The accent until the user picks one (ACCENT_COLOR). */
export const defaultAccent = process.env.NEXT_PUBLIC_ACCENT_COLOR || "turquoise";
