import React from 'react';
import { AlertCircle, LoaderCircle, RefreshCw, SearchX } from 'lucide-react';

type AsyncStateProps = {
  kind: 'loading' | 'error' | 'empty';
  title: string;
  description: string;
  onRetry?: () => void;
  retryLabel?: string;
};

export default function AsyncState({
  kind,
  title,
  description,
  onRetry,
  retryLabel = 'Try again',
}: AsyncStateProps) {
  const Icon = kind === 'error' ? AlertCircle : kind === 'empty' ? SearchX : LoaderCircle;

  return (
    <section
      className={'async-state async-state--' + kind}
      role={kind === 'error' ? 'alert' : 'status'}
      aria-live={kind === 'error' ? 'assertive' : 'polite'}
    >
      <span className="async-state__icon" aria-hidden="true">
        <Icon size={22} className={kind === 'loading' ? 'async-state__spinner' : undefined} />
      </span>
      <div className="async-state__copy">
        <h2>{title}</h2>
        <p>{description}</p>
      </div>
      {onRetry && kind !== 'loading' && (
        <button className="btn btn-outline async-state__retry" type="button" onClick={onRetry}>
          <RefreshCw size={14} aria-hidden="true" />
          {retryLabel}
        </button>
      )}
    </section>
  );
}
