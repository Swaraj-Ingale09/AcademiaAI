/**
 * Frontend environment configuration with validation.
 * Fails fast in development, warns in production.
 */

interface EnvConfig {
  API_URL: string;
  APP_ENV: 'development' | 'production' | 'test';
  IS_PROD: boolean;
  IS_DEV: boolean;
}

function getEnv(key: string, defaultValue?: string): string {
  const value = (import.meta.env[key] as string | undefined) ?? defaultValue;
  if (value === undefined || value === '') {
    const msg = `Missing environment variable: ${key}`;
    if (import.meta.env.DEV) {
      console.warn(`[env] ${msg} — using fallback`);
    }
    if (!defaultValue) {
      throw new Error(msg);
    }
    return defaultValue;
  }
  return value;
}

const config: EnvConfig = {
  API_URL: getEnv('VITE_API_URL', '/api'),
  APP_ENV: (getEnv('VITE_APP_ENV', 'development') as EnvConfig['APP_ENV']),
  IS_PROD: import.meta.env.PROD,
  IS_DEV: import.meta.env.DEV,
};

if (config.IS_DEV) {
  console.log('[env] Config loaded:', { ...config });
}

export default config;
export const { API_URL, APP_ENV, IS_PROD, IS_DEV } = config;
