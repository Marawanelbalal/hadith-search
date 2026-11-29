import { useLanguage } from '../../i18n/useLanguage';
import { CHOICES, type Choice } from './choices';

interface GradeControlsProps {
  value: Choice | null;
  onChange: (choice: Choice) => void;
  disabled: boolean;
}

/** Grade 0/1/2 plus Unresolved and Skip, as one keyboard-friendly radio group. */
const GradeControls = ({ value, onChange, disabled }: GradeControlsProps) => {
  const { t } = useLanguage();
  return (
    <div role="radiogroup" aria-label={t('item.grade')} className="flex flex-wrap gap-2">
      {CHOICES.map((choice) => {
        const selected = value === choice.value;
        const isGrade = choice.value.length === 1;
        return (
          <button
            key={choice.value}
            type="button"
            role="radio"
            aria-checked={selected}
            disabled={disabled}
            onClick={() => onChange(choice.value)}
            className={`flex items-center gap-2 px-4 py-3 rounded-lg border-2 font-ui-label transition-colors disabled:opacity-50 ${
              selected
                ? 'border-primary dark:border-dark-primary bg-primary text-on-primary dark:bg-dark-primary dark:text-dark-on-primary'
                : 'border-outline-variant dark:border-dark-outline-variant hover:border-primary dark:hover:border-dark-primary'
            }`}
          >
            <kbd aria-hidden="true" className="text-xs font-mono px-1.5 py-0.5 rounded border border-current opacity-70">{choice.key}</kbd>
            {isGrade && <span className="font-bold">{choice.value}</span>}
            <span>{t(choice.labelKey)}</span>
          </button>
        );
      })}
    </div>
  );
};

export default GradeControls;
