import { DatePipe } from '@angular/common';
import { Component, inject, signal } from '@angular/core';
import { FormControl, ReactiveFormsModule, Validators } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MAT_DIALOG_DATA, MatDialogModule, MatDialogRef } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { Observable } from 'rxjs';
import { Clash, LeaveRequest } from '../core/models';
import { LeaveDates } from './leave-dates';

export interface DecisionData {
  action: 'Approve' | 'Reject' | 'Cancel';
  request: LeaveRequest;
  clashes?: Observable<Clash[]>;
}

/** Closes with the reason ('' when there is none), or undefined when the user goes back. */
@Component({
  selector: 'app-decision-dialog',
  imports: [
    DatePipe,
    LeaveDates,
    ReactiveFormsModule,
    MatButtonModule,
    MatDialogModule,
    MatFormFieldModule,
    MatInputModule,
  ],
  template: `
    <h2 mat-dialog-title>{{ data.action }} this leave?</h2>
    <mat-dialog-content>
      <p>
        {{ data.request.employee_name }}, {{ data.request | leaveDates }}, days:
        {{ data.request.days }}
      </p>
      @for (clash of clashes(); track $index) {
        <p class="clash">
          {{ clash.employee_name }} is already off: {{ clash.start_date | date: 'd MMM' }} to
          {{ clash.end_date | date: 'd MMM' }}
        </p>
      }
      @if (clashError()) {
        <p class="clash">Could not check who else is off.</p>
      }
      @if (data.action === 'Reject') {
        <mat-form-field>
          <mat-label>Reason</mat-label>
          <textarea matInput rows="3" [formControl]="reason"></textarea>
          <mat-error>Write a reason</mat-error>
        </mat-form-field>
      }
    </mat-dialog-content>
    <mat-dialog-actions>
      <button mat-button type="button" [mat-dialog-close]="undefined">Back</button>
      <button mat-flat-button type="button" (click)="confirm()">{{ data.action }}</button>
    </mat-dialog-actions>
  `,
  styles: `
    .clash {
      padding: 10px 12px;
      border-radius: 8px;
      background: var(--warm);
      color: var(--warm-text);
    }
  `,
})
export class DecisionDialog {
  private dialog = inject<MatDialogRef<DecisionDialog, string>>(MatDialogRef);
  data = inject<DecisionData>(MAT_DIALOG_DATA);

  clashes = signal<Clash[]>([]);
  clashError = signal(false);

  constructor() {
    this.data.clashes?.subscribe({
      next: (list) => this.clashes.set(list),
      error: () => this.clashError.set(true),
    });
  }

  // \S: at least one character that is not a space
  reason = new FormControl('', {
    nonNullable: true,
    validators: [Validators.required, Validators.pattern(/\S/), Validators.maxLength(200)],
  });

  confirm() {
    if (this.data.action === 'Reject' && this.reason.invalid) {
      this.reason.markAsTouched();
      return;
    }
    this.dialog.close(this.reason.value.trim());
  }
}
