const assert = require('node:assert/strict')
const hre = require('hardhat')
const { FheTypes } = require('@cofhe/sdk')
const { prepareOffer, bindTerms } = require('../provider')

const day = (iso) => Date.parse(iso + 'T00:00:00Z') / 86400000
const today = day('2027-01-11')
const terms = [
  [500000, day('2027-01-15'), today],
  [500000, day('2027-01-14'), today],
]
async function newRound(inputTerms = terms) {
  assert.ok(['hardhat', 'localAnvil'].includes(hre.network.name))
  assert.equal((await hre.ethers.provider.getNetwork()).chainId, 31337n)
  const [viewer, c, d, stranger] = await hre.ethers.getSigners()
  const block = await hre.ethers.provider.getBlock('latest')
  const expiry = block.timestamp + 600
  const contract = await hre.ethers.deployContract(
    'FeeRoutePrivateComparison',
    [
      [c.address, d.address],
      viewer.address,
      expiry,
      today,
      today + 4,
      500000,
      inputTerms,
    ],
  )
  await contract.waitForDeployment()
  const id = await contract.roundId()
  return { viewer, c, d, stranger, contract, id, expiry }
}
async function submission(r, signer, price, index) {
  const client = await hre.cofhe.createClientWithBatteries(signer)
  const encrypted = await prepareOffer(
    client,
    await r.contract.getAddress(),
    price,
  )
  return [r.id, bindTerms(r.id, signer.address, terms[index]), ...encrypted]
}
async function submit(r, signer, price, index) {
  const args = await submission(r, signer, price, index)
  await (await r.contract.connect(signer).submit(...args)).wait()
  return args
}
async function read(r) {
  const handles = await r.contract.connect(r.viewer).output(r.id)
  const client = await hre.cofhe.createClientWithBatteries(r.viewer)
  return [
    await client.decryptForView(handles[0], FheTypes.Uint8).execute(),
    await client.decryptForView(handles[1], FheTypes.Uint64).execute(),
  ]
}
describe('Local simulation — no live encryption', function () {
  before(async function () {
    if (hre.network.name === 'localAnvil') {
      assert.equal(hre.network.config.url, 'http://127.0.0.1:18547')
      assert.match(
        await hre.network.provider.send('web3_clientVersion'),
        /anvil/i,
      )
      assert.equal((await hre.ethers.provider.getNetwork()).chainId, 31337n)
      // The official fixture installer targets Hardhat's RPC dialect. Anvil implements it.
      const fixtureEnv = Object.create(hre)
      Object.defineProperty(fixtureEnv, 'network', {
        value: {
          ...hre.network,
          name: 'hardhat',
          provider: hre.network.provider,
        },
      })
      await require('@cofhe/hardhat-plugin').deployMocks(fixtureEnv, {
        gasWarning: false,
      })
    }
  })
  it('only the round operator may cancel before close', async () => {
    const r = await newRound()
    await assert.rejects(
      r.contract.connect(r.stranger).cancel(r.id),
      /operator only|Transaction reverted/,
    )
    await (await r.contract.cancel(r.id)).wait()
    const args = await submission(r, r.c, 58300000n, 0)
    await assert.rejects(
      r.contract.connect(r.c).submit(...args),
      /round cancelled/,
    )
  })
  // The first pair corresponds to the two eligible transparent offers.
  for (const [label, c, d] of [
    ['default', 58300000n, 58900000n],
    ['reverse prices', 59100000n, 58800000n],
    ['tie', 58000000n, 58000000n],
  ]) {
    it('matches transparent minimum and stable ID for ' + label, async () => {
      const r = await newRound()
      await submit(r, r.d, d, 1)
      await assert.rejects(r.contract.output(r.id), /await both offers/)
      await submit(r, r.c, c, 0)
      const [id, price] = await read(r)
      assert.equal(BigInt(id), c <= d ? 3n : 4n)
      assert.equal(BigInt(price), c <= d ? c : d)
    })
  }
  it('denies both output handles to an unauthorised viewer', async () => {
    const r = await newRound()
    await submit(r, r.c, 58300000n, 0)
    await submit(r, r.d, 58900000n, 1)
    await assert.rejects(
      r.contract.connect(r.stranger).output(r.id),
      /viewer only|Transaction reverted/,
    )
    const [id, price] = await r.contract.output(r.id)
    const client = await hre.cofhe.createClientWithBatteries(r.stranger)
    for (const [handle, type] of [
      [id, FheTypes.Uint8],
      [price, FheTypes.Uint64],
    ]) {
      await assert.rejects(client.decryptForView(handle, type).execute())
    }
  })
  it('requires allowlisted provider, correct terms, fresh round and one submission', async () => {
    const r = await newRound()
    const args = await submission(r, r.c, 58300000n, 0)
    await assert.rejects(
      r.contract.connect(r.stranger).submit(...args),
      /provider only/,
    )
    await assert.rejects(
      r.contract
        .connect(r.c)
        .submit(args[0], hre.ethers.ZeroHash, ...args.slice(2)),
      /incorrect terms/,
    )
    const other = await newRound()
    assert.notEqual(other.id, r.id)
    await assert.rejects(
      other.contract.connect(r.c).submit(...args),
      /stale round/,
    )
    await (await r.contract.connect(r.c).submit(...args)).wait()
    await assert.rejects(
      r.contract.connect(r.c).submit(...args),
      /duplicate offer/,
    )
  })
  it('rejects the second price at the expiry boundary', async () => {
    const r = await newRound()
    await submit(r, r.c, 58300000n, 0)
    const args = await submission(r, r.d, 58900000n, 1)
    await hre.network.provider.send('evm_setNextBlockTimestamp', [r.expiry])
    await assert.rejects(r.contract.connect(r.d).submit(...args), /stale round/)
    assert.equal(await r.contract.closed(), false)
  })
  it('rejects late receipt before opening', async () => {
    await assert.rejects(
      newRound([terms[0], [500000, today + 5, today]]),
      /ineligible terms/,
    )
  })
})
