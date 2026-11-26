import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { MatSnackBar } from '@angular/material/snack-bar';
import { render, screen, waitFor, within } from '@testing-library/angular';
import userEvent from '@testing-library/user-event';
import { makeRequest } from '../../../testing/data';
import { ApprovalsPage } from './approvals-page';

describe('ApprovalsPage', () => {
  const snackBar = { open: vi.fn() };
  let server: HttpTestingController;

  beforeEach(async () => {
    snackBar.open.mockClear();
    await render(ApprovalsPage, {
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: MatSnackBar, useValue: snackBar },
      ],
    });
    server = TestBed.inject(HttpTestingController);
    server
      .expectOne((call) => call.url === '/api/leave-requests')
      .flush({ items: [makeRequest(1), makeRequest(2)], next_cursor: null });
    await screen.findByText('Reason 1');
  });

  async function choose(action: string) {
    await userEvent.click(screen.getAllByRole('button', { name: action })[0]);
    return within(await screen.findByRole('dialog'));
  }

  async function approveFirst() {
    const dialog = await choose('Approve');
    await userEvent.click(dialog.getByRole('button', { name: 'Approve' }));
    await waitFor(() => expect(screen.queryByText('Reason 1')).toBeNull());
    return server.expectOne('/api/leave-requests/1/approve');
  }

  it('takes the row away at once', async () => {
    const call = await approveFirst();
    expect(call.request.body).toEqual({ version: 1 });
    call.flush(makeRequest(1));
    expect(screen.queryByText('Reason 1')).toBeNull();
    expect(snackBar.open.mock.calls[0][0]).toBe('Leave approved');
  });

  it('warns when someone in the team is already off', async () => {
    const dialog = await choose('Approve');
    server
      .expectOne('/api/leave-requests/1/clashes')
      .flush([{ employee_name: 'Joel Mathew', start_date: '2026-12-07', end_date: '2026-12-09' }]);
    expect(await dialog.findByText(/Joel Mathew is already off/)).toBeTruthy();
  });

  it('still lets the manager approve when the check fails', async () => {
    const dialog = await choose('Approve');
    server
      .expectOne('/api/leave-requests/1/clashes')
      .flush(null, { status: 500, statusText: 'Error' });
    expect(await dialog.findByText('Could not check who else is off.')).toBeTruthy();
    expect(dialog.getByRole('button', { name: 'Approve' })).toBeTruthy();
  });

  it('puts the row back when the server refuses', async () => {
    const call = await approveFirst();
    call.flush(
      { error: { code: 'STALE_REQUEST', message: 'reload it' } },
      { status: 409, statusText: 'Conflict' },
    );
    expect(await screen.findByText('Reason 1')).toBeTruthy();
    expect(snackBar.open.mock.calls[0][0]).toBe('Reload it');
  });

  it('needs a reason to reject', async () => {
    const dialog = await choose('Reject');
    await userEvent.type(dialog.getByLabelText('Reason'), '   ');
    await userEvent.click(dialog.getByRole('button', { name: 'Reject' }));
    expect(await dialog.findByText('Write a reason')).toBeTruthy();
    server.expectNone('/api/leave-requests/1/reject');
  });

  it.each(['Approve', 'Reject'])(
    'does nothing when the manager goes back from %s',
    async (action) => {
      const dialog = await choose(action);
      await userEvent.click(dialog.getByRole('button', { name: 'Back' }));
      await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull());
      server.expectNone(`/api/leave-requests/1/${action.toLowerCase()}`);
      expect(screen.getByText('Reason 1')).toBeTruthy();
    },
  );
});
