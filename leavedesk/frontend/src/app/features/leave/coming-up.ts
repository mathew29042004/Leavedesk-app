import { DatePipe } from '@angular/common';
import { Component, OnInit, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { AuthStore } from '../../core/auth/auth-store';
import { Holiday, LeaveRequest } from '../../core/models';
import { NotificationsStore } from '../notifications/notifications-store';
import { LeaveApi } from './leave-api';

/** Today as 2026-12-07, in the computer's own time zone. */
export function todayText(): string {
  const now = new Date();
  const month = String(now.getMonth() + 1).padStart(2, '0');
  return `${now.getFullYear()}-${month}-${String(now.getDate()).padStart(2, '0')}`;
}

/** "today", "tomorrow" or "in 5 days" */
export function daysUntil(date: string, today: string): string {
  const days = Math.round((Date.parse(date) - Date.parse(today)) / 86_400_000);
  if (days <= 0) {
    return 'today';
  }
  if (days === 1) {
    return 'tomorrow';
  }
  return `in ${days} days`;
}

@Component({
  selector: 'app-coming-up',
  imports: [DatePipe],
  template: `
    @if (leave() || holiday()) {
      <section class="coming-up" aria-label="Coming up">
        @if (leave(); as item) {
          <p>
            <span class="label">Your next leave</span>
            <strong>{{ item.start_date | date: 'EEE d MMM' }}</strong>
            {{ when(item.start_date) }}
          </p>
        }
        @if (holiday(); as item) {
          <p>
            <span class="label">Next holiday</span>
            <strong>{{ item.name }}, {{ item.day | date: 'EEE d MMM' }}</strong>
            {{ when(item.day) }}
          </p>
        }
      </section>
    }
  `,
  styles: `
    .coming-up {
      display: flex;
      flex-wrap: wrap;
      gap: 12px 32px;
      margin-bottom: 20px;
      padding: 14px 20px;
      border-left: 4px solid var(--marigold);
      border-radius: 8px;
      background: var(--card);
    }
    p {
      margin: 0;
    }
    .label {
      display: block;
      color: var(--grey-text);
      font-size: 13px;
    }
  `,
})
export class ComingUp implements OnInit {
  private api = inject(LeaveApi);
  private auth = inject(AuthStore);

  leave = signal<LeaveRequest | null>(null);
  holiday = signal<Holiday | null>(null);

  constructor() {
    // an approval may have just arrived
    inject(NotificationsStore)
      .received.pipe(takeUntilDestroyed())
      .subscribe(() => this.loadLeave());
  }

  ngOnInit() {
    this.loadLeave();
    this.api.holidays().subscribe({
      next: (list) => this.holiday.set(list[0] ?? null),
      error: () => this.holiday.set(null),
    });
  }

  loadLeave() {
    const today = todayText();
    this.api.upcomingLeave(this.auth.user()!.id).subscribe({
      next: (page) => {
        // the list is newest first, so the last one still ahead is the next one
        const ahead = page.items.filter((item) => item.end_date >= today);
        this.leave.set(ahead.length > 0 ? ahead[ahead.length - 1] : null);
      },
      error: () => this.leave.set(null),
    });
  }

  when(date: string): string {
    return daysUntil(date, todayText());
  }
}
