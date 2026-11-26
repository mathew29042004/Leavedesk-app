import { Injectable, inject, signal } from '@angular/core';
import { MatSnackBar } from '@angular/material/snack-bar';
import { Observable } from 'rxjs';
import { errorMessage } from '../../core/api-error';
import { LeaveRequest, LoadState } from '../../core/models';
import { LeaveApi } from '../leave/leave-api';

@Injectable()
export class ApprovalsStore {
  private api = inject(LeaveApi);
  private snackBar = inject(MatSnackBar);

  requests = signal<LeaveRequest[]>([]);
  state = signal<LoadState>('loading');

  load() {
    this.state.set('loading');
    this.api.teamPending().subscribe({
      next: (page) => {
        this.requests.set(page.items);
        this.state.set('success');
      },
      error: () => this.state.set('error'),
    });
  }

  approve(request: LeaveRequest) {
    this.decide(request, this.api.approve(request.id, request.version), 'Leave approved');
  }

  reject(request: LeaveRequest, reason: string) {
    this.decide(request, this.api.reject(request.id, request.version, reason), 'Leave rejected');
  }

  private decide(request: LeaveRequest, call: Observable<LeaveRequest>, doneText: string) {
    // take the row away now and put it back if the server says no
    const index = this.requests().indexOf(request);
    this.requests.update((list) => list.filter((item) => item !== request));
    call.subscribe({
      next: () => this.snackBar.open(doneText, 'OK', { duration: 4000 }),
      error: (error) => {
        this.requests.update((list) => [...list.slice(0, index), request, ...list.slice(index)]);
        this.snackBar.open(errorMessage(error), 'OK', { duration: 6000 });
      },
    });
  }
}
