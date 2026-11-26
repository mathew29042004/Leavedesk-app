import { DatePipe, TitleCasePipe } from '@angular/common';
import { Component, inject, signal } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MAT_DIALOG_DATA, MatDialogModule } from '@angular/material/dialog';
import { HistoryStep, LoadState } from '../core/models';
import { LeaveApi } from '../features/leave/leave-api';
import { ListState } from './list-state';

/** The steps of one request: who submitted, approved, rejected or cancelled it, and when. */
@Component({
  selector: 'app-history-dialog',
  imports: [DatePipe, TitleCasePipe, MatButtonModule, MatDialogModule, ListState],
  template: `
    <h2 mat-dialog-title>History</h2>
    <mat-dialog-content>
      <ol>
        @for (step of steps(); track $index) {
          <li>
            <strong>{{ step.action | titlecase }}</strong> by {{ step.actor_name }}
            <small>{{ step.at | date: 'd MMM y, HH:mm' }}</small>
          </li>
        }
      </ol>
      <app-list-state
        [state]="state()"
        [empty]="steps().length === 0"
        emptyText="No history yet"
        (retry)="load()"
      />
    </mat-dialog-content>
    <mat-dialog-actions>
      <button mat-button type="button" mat-dialog-close>Close</button>
    </mat-dialog-actions>
  `,
  styles: `
    ol {
      margin: 0;
      padding-left: 20px;
    }
    li {
      padding: 6px 0;
    }
    small {
      display: block;
      color: var(--grey-text);
    }
  `,
})
export class HistoryDialog {
  private api = inject(LeaveApi);
  private requestId = inject<number>(MAT_DIALOG_DATA);

  steps = signal<HistoryStep[]>([]);
  state = signal<LoadState>('loading');

  constructor() {
    this.load();
  }

  load() {
    this.state.set('loading');
    this.api.history(this.requestId).subscribe({
      next: (steps) => {
        this.steps.set(steps);
        this.state.set('success');
      },
      error: () => this.state.set('error'),
    });
  }
}
