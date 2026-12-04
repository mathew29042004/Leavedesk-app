import { DatePipe, formatDate } from '@angular/common';
import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { AbstractControl, FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatSelectModule } from '@angular/material/select';
import { MatSnackBar } from '@angular/material/snack-bar';
import { Router, RouterLink } from '@angular/router';
import { Observable, catchError, debounceTime, map, of, switchMap } from 'rxjs';
import { errorMessage } from '../../core/api-error';
import { DayPart, Holiday, LeaveType, LoadState, LongWeekend } from '../../core/models';
import { ListState } from '../../shared/list-state';
import { LeaveApi } from './leave-api';

// dates are yyyy-mm-dd text, so they can be compared directly
export function checkDates(form: AbstractControl) {
  const { start_date, end_date, day_part } = form.value;
  if (!start_date || !end_date) {
    return null;
  }
  if (end_date < start_date) {
    return { dates: 'End date is before the start date' };
  }
  if (day_part !== 'FULL' && start_date !== end_date) {
    return { dates: 'A half day must be a single date' };
  }
  return null;
}

@Component({
  selector: 'app-apply-page',
  imports: [
    DatePipe,
    ListState,
    ReactiveFormsModule,
    RouterLink,
    MatButtonModule,
    MatFormFieldModule,
    MatInputModule,
    MatSelectModule,
  ],
  templateUrl: './apply-page.html',
  styleUrl: './apply-page.css',
})
export class ApplyPage implements OnInit {
  private api = inject(LeaveApi);
  private router = inject(Router);
  private snackBar = inject(MatSnackBar);

  sending = signal(false);
  serverError = signal('');
  days = signal<number | null>(null);
  // days on which the team would have too few people at work
  shortDays = signal<string[]>([]);
  // for example "Wed 16 Dec, Thu 17 Dec and 2 more days"
  shortList = computed(() => {
    const days = this.shortDays();
    const shown = days.slice(0, 3).map((day) => formatDate(day, 'EEE d MMM', 'en'));
    const more = days.length - shown.length;
    return shown.join(', ') + (more > 0 ? ` and ${more} more ${more === 1 ? 'day' : 'days'}` : '');
  });
  holidays = signal<Holiday[]>([]);
  holidayState = signal<LoadState>('loading');
  longWeekends = signal<LongWeekend[]>([]);
  weekendState = signal<LoadState>('loading');

  // the same key for every try, so a double click cannot create two requests
  private key = crypto.randomUUID();

  form = inject(FormBuilder).nonNullable.group(
    {
      leave_type: ['ANNUAL' as LeaveType, Validators.required],
      start_date: ['', Validators.required],
      end_date: ['', Validators.required],
      day_part: ['FULL' as DayPart, Validators.required],
      reason: ['', [Validators.required, Validators.minLength(3), Validators.maxLength(200)]],
    },
    { validators: checkDates },
  );

  constructor() {
    // ask the server how many days the chosen dates would use
    this.form.valueChanges
      .pipe(
        debounceTime(300),
        switchMap(() => this.previewDays()),
        takeUntilDestroyed(),
      )
      .subscribe((days) => this.days.set(days));

    this.form.valueChanges
      .pipe(
        debounceTime(300),
        switchMap(() => this.previewCover()),
        takeUntilDestroyed(),
      )
      .subscribe((days) => this.shortDays.set(days));
  }

  private previewCover(): Observable<string[]> {
    const { start_date, end_date, day_part } = this.form.getRawValue();
    if (!start_date || !end_date || this.form.hasError('dates')) {
      return of([]);
    }
    return this.api.cover(start_date, end_date, day_part).pipe(
      map((result) => result.short_days),
      // only a warning, so a failed check shows nothing
      catchError(() => of([])),
    );
  }

  private previewDays(): Observable<number | null> {
    const { start_date, end_date, day_part } = this.form.getRawValue();
    if (!start_date || !end_date || this.form.hasError('dates')) {
      return of(null);
    }
    return this.api.days(start_date, end_date, day_part).pipe(
      map((result) => result.days),
      catchError(() => of(null)),
    );
  }

  ngOnInit() {
    this.loadHolidays();
    this.loadLongWeekends();
  }

  loadHolidays() {
    this.holidayState.set('loading');
    this.api.holidays().subscribe({
      next: (list) => {
        this.holidays.set(list.slice(0, 5));
        this.holidayState.set('success');
      },
      error: () => this.holidayState.set('error'),
    });
  }

  loadLongWeekends() {
    this.weekendState.set('loading');
    this.api.longWeekends().subscribe({
      next: (list) => {
        this.longWeekends.set(list.slice(0, 4));
        this.weekendState.set('success');
      },
      error: () => this.weekendState.set('error'),
    });
  }

  useDates(item: LongWeekend) {
    this.form.patchValue({
      leave_type: 'ANNUAL',
      start_date: item.leave_start,
      end_date: item.leave_end,
      day_part: 'FULL',
    });
  }

  submit() {
    if (this.form.invalid) {
      this.form.markAllAsTouched();
      return;
    }
    this.sending.set(true);
    this.serverError.set('');
    this.api.apply(this.form.getRawValue(), this.key).subscribe({
      next: () => {
        this.snackBar.open('Leave requested', 'OK', { duration: 4000 });
        this.router.navigateByUrl('/leave');
      },
      error: (error) => {
        this.sending.set(false);
        this.serverError.set(errorMessage(error));
      },
    });
  }
}
