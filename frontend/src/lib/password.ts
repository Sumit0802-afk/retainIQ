/** The same rules as password_problems in backend/app/core/security.py. The API has the final say. */
export function passwordRules(password: string, personal: string[] = []) {
  const lower = password.toLowerCase();
  return [
    { label: "8 or more characters", met: password.length >= 8 },
    { label: "a small letter", met: /[a-z]/.test(password) },
    { label: "a capital letter", met: /[A-Z]/.test(password) },
    { label: "a number", met: /\d/.test(password) },
    { label: "a symbol", met: /[^A-Za-z0-9\s]/.test(password) },
    { label: "nothing from your username or email", met: password !== "" && !personal.some((word) => word.length >= 4 && lower.includes(word.toLowerCase())) },
  ];
}

export const isStrong = (password: string, personal?: string[]) => password.length <= 128 && passwordRules(password, personal).every((rule) => rule.met);
