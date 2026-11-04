// Owner-confirmed software price. Hosting is a separate Google Cloud charge.
export const SOFTWARE_PRICE_USD = 10;
export const SOFTWARE_PRICE_UNIT = 'per user per month';
export function monthlySoftwareEstimate(users) {
  return Number.isSafeInteger(users) && users > 0 && Number.isSafeInteger(users * SOFTWARE_PRICE_USD)
    ? users * SOFTWARE_PRICE_USD : null;
}
