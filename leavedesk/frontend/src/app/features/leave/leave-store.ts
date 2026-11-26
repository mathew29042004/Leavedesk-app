import { Injectable, computed, inject, signal } from '@angular/core';
import { AuthStore } from '../../core/auth/auth-store';
import { Balance, LeaveRequest, LeaveStatus, LoadState } from '../../core/models';
import { LeaveApi } from './leave-api';

@Injectable()
export class LeaveStore {
  private api = inject(LeaveApi);
  private auth = inject(AuthStore);

  requests = signal<LeaveRequest[]>([]);
  state = signal<LoadState>('loading');
  balances = signal<Balance[]>([]);
  balanceState = signal<LoadState>('loading');
  status = signal<LeaveStatus | ''>('');

  // cursors of the pages we have been through; null is the first page
  private cursors = signal<(string | null)[]>([null]);
  private nextCursor = signal<string | null>(null);

  totalDaysLeft = computed(() => this.balances().reduce((sum, b) => sum + b.remaining, 0));
  hasNext = computed(() => this.nextCursor() !== null);
  hasPrevious = computed(() => this.cursors().length > 1);

  load() {
    this.loadBalances();
    this.loadRequests();
  }

  setStatus(status: LeaveStatus | '') {
    this.status.set(status);
    this.cursors.set([null]);
    this.loadRequests();
  }

  nextPage() {
    this.cursors.update((list) => [...list, this.nextCursor()]);
    this.loadRequests();
  }

  previousPage() {
    this.cursors.update((list) => list.slice(0, -1));
    this.loadRequests();
  }

  loadBalances() {
    this.api.balances(this.userId()).subscribe({
      next: (balances) => {
        this.balances.set(balances);
        this.balanceState.set('success');
      },
      error: () => this.balanceState.set('error'),
    });
  }

  loadRequests() {
    const cursor = this.cursors()[this.cursors().length - 1];
    this.state.set('loading');
    this.api.myRequests(this.userId(), this.status(), cursor).subscribe({
      next: (page) => {
        this.requests.set(page.items);
        this.nextCursor.set(page.next_cursor);
        this.state.set('success');
      },
      error: () => this.state.set('error'),
    });
  }

  private userId() {
    return this.auth.user()!.id;
  }
}
