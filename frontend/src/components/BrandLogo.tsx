import React from 'react';

type BrandLogoProps = {
  compact?: boolean;
  light?: boolean;
};

export default function BrandLogo({ compact = false, light = true }: BrandLogoProps) {
  // The uploaded company logo uses a white background and a blue wordmark.
  // Keep the original artwork and tagline legible in both portal headers.
  const backgroundColor = light ? '#FFFFFF' : 'transparent';

  return (
    <div
      className="sysintelli-brand"
      aria-label="SysIntelli — we do IT for you"
      style={{
        display: 'inline-flex',
        alignItems: 'center',
        gap: compact ? 5 : 7,
        minWidth: 0,
        padding: '2px 4px',
        background: backgroundColor,
        borderRadius: 6,
      }}
    >
      <img
        src="/sysintelli-logo-symbol.webp"
        alt=""
        width={compact ? 34 : 46}
        height={compact ? 29 : 39}
        style={{ display: 'block', flex: '0 0 auto', objectFit: 'contain' }}
      />
      <span style={{ display: 'flex', flexDirection: 'column', minWidth: 0, lineHeight: 1.05 }}>
        <span
          style={{
            color: '#1262A4',
            fontSize: compact ? 16 : 21,
            fontWeight: 800,
            fontStyle: 'italic',
            letterSpacing: '-.7px',
            whiteSpace: 'nowrap',
          }}
        >
          SysIntelli
        </span>
        {!compact && (
          <span
            style={{
              color: '#6B7280',
              fontSize: 10,
              fontWeight: 600,
              letterSpacing: '.01em',
              marginTop: 3,
              whiteSpace: 'nowrap',
            }}
          >
            we do IT for you...
          </span>
        )}
      </span>
    </div>
  );
}
