/** Country codes for mobile numbers, India first. */
export const COUNTRIES = [
  ["IN", "India", "+91"], ["AU", "Australia", "+61"], ["BD", "Bangladesh", "+880"], ["BR", "Brazil", "+55"], ["CA", "Canada", "+1"], ["FR", "France", "+33"],
  ["DE", "Germany", "+49"], ["ID", "Indonesia", "+62"], ["IE", "Ireland", "+353"], ["IT", "Italy", "+39"], ["JP", "Japan", "+81"], ["KE", "Kenya", "+254"],
  ["MY", "Malaysia", "+60"], ["NP", "Nepal", "+977"], ["NL", "Netherlands", "+31"], ["NZ", "New Zealand", "+64"], ["NG", "Nigeria", "+234"], ["PK", "Pakistan", "+92"],
  ["PH", "Philippines", "+63"], ["QA", "Qatar", "+974"], ["SA", "Saudi Arabia", "+966"], ["SG", "Singapore", "+65"], ["ZA", "South Africa", "+27"], ["ES", "Spain", "+34"],
  ["LK", "Sri Lanka", "+94"], ["AE", "United Arab Emirates", "+971"], ["GB", "United Kingdom", "+44"], ["US", "United States", "+1"],
].map(([id, name, code]) => ({ id, name, code }));

export const isMobileNumber = (code: string, number: string) => (code === "+91" ? /^[6-9]\d{9}$/ : /^\d{6,12}$/).test(number.replace(/[\s-]/g, ""));
