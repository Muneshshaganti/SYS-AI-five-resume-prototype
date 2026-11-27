import React from 'react';
import { legacyHelpers } from '../../lib/legacy-html';

export default function Analytics() {
  return <div className="w-full" dangerouslySetInnerHTML={{ __html: legacyHelpers.HR.analytics() }} />;
}
