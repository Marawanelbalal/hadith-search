import { describe, expect, it } from 'vitest';
import { render, screen } from '@testing-library/react';
import { choiceFromKey, choiceFromLabel, needsEvidence, toLabelInput } from './choices';
import Markdown from '../Markdown';

describe('grade choices', () => {
  it('maps keys, labels and payloads consistently', () => {
    expect(choiceFromKey('2')).toBe('2');
    expect(choiceFromKey('u')).toBe('unresolved');
    expect(choiceFromKey('S')).toBe('skipped');
    expect(choiceFromKey('x')).toBeNull();
    expect(toLabelInput('1')).toEqual({ status: 'graded', grade: 1 });
    expect(toLabelInput('unresolved')).toEqual({ status: 'unresolved', grade: null });
    expect(needsEvidence('1') && needsEvidence('2') && !needsEvidence('0') && !needsEvidence('skipped')).toBe(true);
    expect(choiceFromLabel({ status: 'graded', grade: 0, evidence_text: null, evidence_start: null,
      evidence_end: null, notes: null, updated_at: '' })).toBe('0');
  });
});

describe('Markdown', () => {
  it('renders headings, lists and bold text', () => {
    render(<Markdown source={'# Title\n\nSome **bold** text.\n\n- one\n- two\n\n1. first'} />);
    expect(screen.getByRole('heading', { name: 'Title' })).toBeTruthy();
    expect(screen.getByText('bold').tagName).toBe('STRONG');
    expect(screen.getAllByRole('listitem')).toHaveLength(3);
  });

  it('never renders HTML from the source', () => {
    const { container } = render(<Markdown source={'<img src=x onerror="alert(1)"> <script>bad()</script>'} />);
    expect(container.querySelector('img')).toBeNull();
    expect(container.querySelector('script')).toBeNull();
    expect(container.textContent).toContain('<img');
  });
});
