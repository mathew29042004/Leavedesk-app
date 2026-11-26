import { TitleCasePipe } from '@angular/common';
import { Component, OnInit, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { MatButtonModule } from '@angular/material/button';
import { MatDialog } from '@angular/material/dialog';
import { MatTableModule } from '@angular/material/table';
import { LeaveRequest } from '../../core/models';
import { LeaveDates } from '../../shared/leave-dates';
import { ListState } from '../../shared/list-state';
import { NotificationsStore } from '../notifications/notifications-store';
import { LeaveApi } from '../leave/leave-api';
import { ApprovalsStore } from './approvals-store';
import { DecisionData, DecisionDialog } from '../../shared/decision-dialog';

@Component({
  selector: 'app-approvals-page',
  imports: [LeaveDates, TitleCasePipe, MatButtonModule, MatTableModule, ListState],
  providers: [ApprovalsStore],
  templateUrl: './approvals-page.html',
  styleUrl: './approvals-page.css',
})
export class ApprovalsPage implements OnInit {
  private api = inject(LeaveApi);
  private dialog = inject(MatDialog);
  store = inject(ApprovalsStore);
  columns = ['employee', 'type', 'dates', 'days', 'reason', 'action'];

  constructor() {
    inject(NotificationsStore)
      .received.pipe(takeUntilDestroyed())
      .subscribe(() => this.store.load());
  }

  ngOnInit() {
    this.store.load();
  }

  decide(action: 'Approve' | 'Reject', request: LeaveRequest) {
    const dialog = this.dialog.open<DecisionDialog, DecisionData, string>(DecisionDialog, {
      data: {
        action,
        request,
        clashes: action === 'Approve' ? this.api.clashes(request.id) : undefined,
      },
    });
    dialog.afterClosed().subscribe((reason) => {
      if (reason === undefined) {
        return;
      }
      if (action === 'Approve') {
        this.store.approve(request);
      } else {
        this.store.reject(request, reason);
      }
    });
  }
}
