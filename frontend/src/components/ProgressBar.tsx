interface ProgressBarProps {
  done: number;
  total: number;
  label: string;
}

const ProgressBar = ({ done, total, label }: ProgressBarProps) => {
  const percent = total ? Math.round((done / total) * 100) : 0;
  return (
    <div className="flex flex-col gap-1">
      <div
        role="progressbar"
        aria-valuemin={0}
        aria-valuemax={total}
        aria-valuenow={done}
        aria-label={label}
        className="h-2 w-full rounded-full bg-surface-container dark:bg-dark-surface-container overflow-hidden"
      >
        <div className="h-full bg-primary dark:bg-dark-primary transition-all" style={{ width: `${percent}%` }} />
      </div>
      <span className="font-ui-caption text-ui-caption text-on-surface-variant dark:text-dark-on-surface-variant">{label}</span>
    </div>
  );
};

export default ProgressBar;
