import {render, screen} from '@testing-library/react';
import {describe, expect, it} from 'vitest';
import {MemoryRouter} from 'react-router-dom';

describe('frontend shell', () => {
  it('renders the product identity', async () => {
    const {default: App} = await import('./main.jsx');
    render(<MemoryRouter><App /></MemoryRouter>);
    expect(screen.getByText(/Checking your session/)).toBeTruthy();
  });
});
