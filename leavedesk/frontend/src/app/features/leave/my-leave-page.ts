import { TitleCasePipe } from '@angular/common';
import { Component, OnInit, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { MatButtonModule } from '@angular/material/button';
import { MatDialog } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatSelectModule } from '@angular/material/select';
import { MatSnackBar } from '@angular/material/snack-bar';
import { MatTableModule } from '@angular/material/table';
import { RouterLink } from '@angular/router';
import { errorMessage } from '../../core/api-error';
import { Balance, LeaveRequest } from '../../core/models';
import { saveCalendarFile } from '../../shared/calendar-file';
import { DecisionData, DecisionDialog } from '../../shared/decision-dialog';
import { HistoryDialog } from '../../shared/history-dialog';
import { LeaveDates } from '../../shared/leave-dates';
import { ListState } from '../../shared/list-state';
import { StatusLabel } from '../../shared/status-label';
import { NotificationsStore } from '../notifications/notifications-store';
import { ComingUp } from './coming-up';
import { LeaveApi } from './leave-api';
import { LeaveStore } from './leave-store';

@Component({
  selector: 'app-my-leave-page',
  imports: [
    LeaveDates,
    TitleCasePipe,
    RouterLink,
    MatButtonModule,
    MatFormFieldModule,
    MatSelectModule,
    MatTableModule,
    ComingUp,
    ListState,
    StatusLabel,
  ],
  providers: [LeaveStore],
  templateUrl: './my-leave-page.html',
  styleUrl: './my-leave-page.css',
})
export class MyLeavePage implements OnInit {
  private api = inject(LeaveApi);
  private dialog = inject(MatDialog);
  private snackBar = inject(MatSnackBar);
  store = inject(LeaveStore);
  columns = ['type', 'dates', 'days', 'reason', 'status', 'action'];

  percentLeft(balance: Balance): number {
    return balance.entitled ? Math.round((balance.remaining / balance.entitled) * 100) : 0;
  }

  constructor() {
    // a request was approved or rejected while this page is open
    inject(NotificationsStore)
      .received.pipe(takeUntilDestroyed())
      .subscribe(() => this.store.load());
  }

  ngOnInit() {
    this.store.load();
  }

  showHistory(request: LeaveRequest) {
    this.dialog.open(HistoryDialog, { data: request.id, width: '400px' });
  }

  addToCalendar(request: LeaveRequest) {
    saveCalendarFile(request);
  }

  cancel(request: LeaveRequest) {
    const dialog = this.dialog.open<DecisionDialog, DecisionData, string>(DecisionDialog, {
      data: { action: 'Cancel', request },
    });
    dialog.afterClosed().subscribe((result) => {
      if (result !== undefined) {
        this.sendCancel(request);
      }
    });
  }

  private sendCancel(request: LeaveRequest) {
    this.api.cancel(request.id).subscribe({
      next: () => {
        this.snackBar.open('Request cancelled', 'OK', { duration: 4000 });
        this.store.load();
      },
      error: (error) => {
        // it may have been approved a moment ago, show what the server has
        this.snackBar.open(errorMessage(error), 'OK', { duration: 6000 });
        this.store.load();
      },
    });
  }
}
