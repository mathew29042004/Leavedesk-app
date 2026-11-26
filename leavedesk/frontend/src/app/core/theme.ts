import { Injectable, signal } from '@angular/core';

const KEY = 'leavedesk-theme';

/** Light or dark. The choice is kept in localStorage, otherwise the computer's setting is used. */
@Injectable({ providedIn: 'root' })
export class ThemeStore {
  dark = signal(startDark());

  constructor() {
    this.show();
  }

  toggle() {
    this.dark.update((dark) => !dark);
    localStorage.setItem(KEY, this.dark() ? 'dark' : 'light');
    this.show();
  }

  private show() {
    document.documentElement.classList.toggle('dark', this.dark());
  }
}

function startDark(): boolean {
  const saved = localStorage.getItem(KEY);
  if (saved) {
    return saved === 'dark';
  }
  return window.matchMedia('(prefers-color-scheme: dark)').matches;
}
