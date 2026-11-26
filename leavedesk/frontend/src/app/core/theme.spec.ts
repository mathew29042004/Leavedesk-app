import { TestBed } from '@angular/core/testing';
import { ThemeStore } from './theme';

describe('ThemeStore', () => {
  beforeEach(() => {
    localStorage.clear();
    document.documentElement.classList.remove('dark');
    window.matchMedia = vi.fn().mockReturnValue({ matches: false });
  });

  it('follows the computer when nothing was chosen', () => {
    window.matchMedia = vi.fn().mockReturnValue({ matches: true });
    expect(TestBed.inject(ThemeStore).dark()).toBe(true);
    expect(document.documentElement.classList.contains('dark')).toBe(true);
  });

  it('switches and remembers the choice', () => {
    const theme = TestBed.inject(ThemeStore);
    expect(theme.dark()).toBe(false);
    theme.toggle();
    expect(document.documentElement.classList.contains('dark')).toBe(true);
    expect(localStorage.getItem('leavedesk-theme')).toBe('dark');

    TestBed.resetTestingModule();
    expect(TestBed.inject(ThemeStore).dark()).toBe(true);
  });
});
