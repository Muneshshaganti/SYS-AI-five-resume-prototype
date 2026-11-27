import React from 'react';
import { legacyHelpers } from '../../lib/legacy-html';

export default function Invitation() {
  return <div className="w-full" dangerouslySetInnerHTML={{ __html: legacyHelpers.CAND.invitation() }} />;
}
