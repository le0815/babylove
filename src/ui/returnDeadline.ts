import { comeBackBefore } from '../core/save';
import { t } from '../i18n/vi';

export function returnDeadline(savedAt: number): string {
  const deadline = new Date(comeBackBefore(savedAt));
  const pad = (n: number) => String(n).padStart(2, '0');
  return t('returnBefore')
    .replace(
      '{time}',
      pad(deadline.getHours()) + ':' + pad(deadline.getMinutes()),
    )
    .replace(
      '{date}',
      pad(deadline.getDate()) + '/' + pad(deadline.getMonth() + 1),
    );
}
