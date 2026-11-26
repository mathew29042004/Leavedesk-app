import { DatePipe } from '@angular/common';
import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { LoadState, TeamCalendar } from '../../core/models';
import { ListState } from '../../shared/list-state';
import { LeaveApi } from '../leave/leave-api';
import { monthDays, monthOf, moveMonth } from './month-days';

@Component({
  selector: 'app-calendar-page',
  imports: [DatePipe, MatButtonModule, ListState],
  templateUrl: './calendar-page.html',
  styleUrl: './calendar-page.css',
})
export class CalendarPage implements OnInit {
  private api = inject(LeaveApi);

  weekdays = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
  month = signal(monthOf(new Date()));
  calendar = signal<TeamCalendar>({ holidays: [], leave: [] });
  state = signal<LoadState>('loading');

  days = computed(() => monthDays(this.month(), this.calendar()));
  // Monday is column 1, so Sunday (0) becomes 7
  firstColumn = computed(() => new Date(`${this.month()}-01T00:00`).getDay() || 7);

  ngOnInit() {
    this.load();
  }

  move(step: number) {
    this.month.update((month) => moveMonth(month, step));
    this.load();
  }

  load() {
    const month = this.month();
    this.state.set('loading');
    this.api.teamCalendar(month).subscribe({
      next: (calendar) => {
        // a slow answer for a month that is no longer shown
        if (month === this.month()) {
          this.calendar.set(calendar);
          this.state.set('success');
        }
      },
      error: () => {
        if (month === this.month()) {
          this.state.set('error');
        }
      },
    });
  }
}
