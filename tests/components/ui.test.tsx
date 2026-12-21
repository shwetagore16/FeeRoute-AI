import {afterEach,expect,it} from 'vitest'
import {cleanup,fireEvent,render,screen} from '@testing-library/react'
import {useState} from 'react'
import {Field,form,Status} from '../../src/work/shared'
import {money} from '../../src/work/types'
afterEach(cleanup)
it('uses field labels and submits the selected account role',()=>{
 function Profile(){const [result,setResult]=useState('');return <form onSubmit={e=>setResult(form(e).role)}><Field label="Role" name="role" initial="student"><option value="student">Student</option><option value="parent">Parent</option></Field><button>Save</button><output>{result}</output></form>}
 render(<Profile/>);fireEvent.change(screen.getByLabelText('Role'),{target:{value:'parent'}});fireEvent.click(screen.getByRole('button'));expect(screen.getByRole('status').textContent).toBe('parent')
})
it('announces a service failure',()=>{render(<Status loading={false} error={Error('Service offline')}/>);expect(screen.getByRole('alert').textContent).toBe('Service offline')})
it('preserves unknown, zero and Indian monetary grouping',()=>{expect(money(null)).toBe('Awaiting terms');expect(money(0)).toContain('0.00');expect(money(58300000)).toContain('5,83,000')})

